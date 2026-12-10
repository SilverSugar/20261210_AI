"""DB 데이터의 논리 스냅샷 — 버전마다 바뀌는 저장 형식(테이블 이름, StreamField 컬럼 형식, 모델 위치)을 지우고
'사용자가 넣은 데이터'만 남긴다. 테스트(DATA-01)와 tools/db_snapshot.py(실제 DB 비교)가 같이 쓴다.
"""
import json

from django.apps import apps

PAGE_FIELDS = [
    'path', 'depth', 'numchild', 'title', 'draft_title', 'slug', 'live', 'has_unpublished_changes',
    'url_path', 'seo_title', 'show_in_menus', 'search_description', 'go_live_at', 'expire_at', 'expired',
    'locked', 'first_published_at', 'last_published_at', 'latest_revision_created_at', 'owner',
]
IMAGE_FIELDS = [
    'title', 'file', 'width', 'height', 'created_at', 'focal_point_x', 'focal_point_y', 'focal_point_width',
    'focal_point_height', 'file_size', 'file_hash', 'collection', 'uploaded_by_user',
]
USER_FIELDS = [
    'username', 'email', 'first_name', 'last_name', 'is_superuser', 'is_staff', 'is_active', 'password',
    'date_joined', 'last_login',
]

# (논리 이름, 후보 모델 라벨들 — 버전에 따라 옮겨 간 위치, 필드 목록(None 이면 그 모델이 직접 가진 필드 전부))
SPEC = [
    ('page', ['wagtailcore.Page'], PAGE_FIELDS),
    ('site', ['wagtailcore.Site'], None),
    ('collection', ['wagtailcore.Collection'], ['path', 'depth', 'numchild', 'name']),
    ('image', ['wagtailimages.Image'], IMAGE_FIELDS),
    ('user', ['auth.User'], USER_FIELDS),
    ('group', ['auth.Group'], ['name']),
    ('tag', ['taggit.Tag'], None),
    ('form_submission', ['wagtailforms.FormSubmission'], None),
    ('search_query', ['wagtailsearchpromotions.Query', 'wagtailsearch.Query'], ['query_string']),
    ('search_query_daily_hits', ['wagtailsearchpromotions.QueryDailyHits', 'wagtailsearch.QueryDailyHits'], None),
    ('base.people', ['base.People'], None),
    ('base.footer_text', ['base.FooterText'], None),
    ('base.home_page', ['base.HomePage'], None),
    ('base.standard_page', ['base.StandardPage'], None),
    ('base.gallery_page', ['base.GalleryPage'], None),
    ('base.form_page', ['base.FormPage'], None),
    ('base.form_field', ['base.FormField'], None),
    ('blog.blog_index_page', ['blog.BlogIndexPage'], None),
    ('blog.blog_page', ['blog.BlogPage'], None),
    ('blog.blog_people_relationship', ['blog.BlogPeopleRelationship'], None),
    ('blog.blog_page_tag', ['blog.BlogPageTag'], None),
    ('breads.country', ['breads.Country'], None),
    ('breads.bread_ingredient', ['breads.BreadIngredient'], None),
    ('breads.bread_type', ['breads.BreadType'], None),
    ('breads.breads_index_page', ['breads.BreadsIndexPage'], None),
    ('breads.bread_page', ['breads.BreadPage'], None),
    ('locations.locations_index_page', ['locations.LocationsIndexPage'], None),
    ('locations.location_page', ['locations.LocationPage'], None),
    ('locations.operating_hours', ['locations.LocationOperatingHours'], None),
]


def _model(labels):
    for label in labels:
        try:
            return apps.get_model(label)
        except LookupError:
            continue
    raise LookupError(f'모델을 찾을 수 없다: {labels}')


def _value(field, obj):
    if field.is_relation and (field.many_to_one or field.one_to_one):
        return getattr(obj, field.attname)
    raw = field.value_from_object(obj)
    if raw is None:
        return None
    if type(field).__name__ == 'StreamField':
        text = field.value_to_string(obj)
        return json.loads(text) if isinstance(text, str) else text
    if isinstance(raw, (bool, int, float, str)):
        return raw
    return field.value_to_string(obj)


def _row(model, obj, field_names):
    meta = model._meta
    if field_names is None:
        fields = [f for f in meta.local_concrete_fields if not f.primary_key or f.is_relation]
    else:
        fields = [meta.get_field(n) for n in field_names]
    row = {'pk': obj.pk}
    for f in fields:
        row[f.name] = _value(f, obj)
    for m2m in meta.local_many_to_many:
        row[m2m.name] = sorted(_ref(o) for o in getattr(obj, m2m.name).all())  # 태그 관리자 포함
    return row


def _ref(obj):
    """다대다 상대를 가리키는 값. 자연 키가 있으면(예: auth.Permission → codename·앱·모델) 그것을 쓴다.
    Permission 같은 행은 버전마다 만들어지는 순서가 달라 id 가 바뀌지만 가리키는 대상은 같기 때문."""
    natural_key = getattr(obj, 'natural_key', None)
    return '.'.join(str(part) for part in natural_key()) if natural_key else obj.pk


def _page_extras(obj):
    ct = obj.content_type
    extras = {'content_type': f'{ct.app_label}.{ct.model}'}
    locale = getattr(obj, 'locale', None)
    extras['locale'] = locale.language_code if locale else None
    return extras


# Wagtail 5.1 이 permission_type 문자열을 Django Permission 으로 바꿨다. 레거시 용어로 맞춰 비교한다.
LEGACY_PAGE_PERMISSION = {
    'add_page': 'add', 'change_page': 'edit', 'publish_page': 'publish', 'bulk_delete_page': 'bulk_delete',
    'lock_page': 'lock', 'unlock_page': 'unlock',
}


def _group_page_permissions():
    model = apps.get_model('wagtailcore.GroupPagePermission')
    rows = []
    for gpp in model.objects.select_related('group', 'page').order_by('group__name', 'page__path'):
        permission = getattr(gpp, 'permission', None)
        if permission is not None:  # Wagtail >= 5.1: Django Permission FK(add_page, change_page, ...)
            perm = LEGACY_PAGE_PERMISSION.get(permission.codename, permission.codename)
        else:  # Wagtail < 5.1: permission_type 문자열(add, edit, publish, ...)
            perm = gpp.permission_type
        rows.append({'group': gpp.group.name, 'page': gpp.page.url_path, 'permission': perm})
    return sorted(rows, key=lambda r: (r['group'], r['page'], r['permission']))


def _strip_block_ids(value):
    """StreamField 블록의 'id' 를 뺀다. fixture 에는 블록 id 가 없어 적재 때마다 새 UUID 가 붙기 때문."""
    if isinstance(value, list):
        return [_strip_block_ids(v) for v in value]
    if isinstance(value, dict):
        is_block = {'type', 'value'} <= set(value)
        return {k: _strip_block_ids(v) for k, v in value.items() if not (is_block and k == 'id')}
    return value


def logical_snapshot(include_block_ids=True):
    """include_block_ids=False: fixture 로 새로 만든 DB(테스트). True: 이미 있는 DB의 업그레이드 전후 비교(도구)."""
    data = {}
    for name, labels, field_names in SPEC:
        model = _model(labels)
        rows = []
        for obj in model.objects.all().order_by('pk'):
            row = _row(model, obj, field_names)
            if name == 'page':
                row.update(_page_extras(obj))
            rows.append(row)
        data[name] = rows
    data['group_page_permission'] = _group_page_permissions()
    return data if include_block_ids else _strip_block_ids(data)
