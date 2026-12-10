"""업무 도메인별 테스트 데이터 Factory.

기준
- 기본값만으로 '화면에 뜰 수 있는' 유효한 데이터를 만든다. 테스트는 검증에 필요한 속성만 재정의한다.
- 의존 관계는 SubFactory/post_generation 으로 Factory 안에서 만든다(빵 → 원산지·종류·이미지, 블로그 글 → 작성자·태그).
- 이름이 같은 참조 데이터(원산지, 종류, 재료, 태그)는 get_or_create 로 재사용해 중복 생성을 막는다.
- 페이지는 데모 사이트 트리의 알맞은 부모(예: 빵 → /home/breads/) 아래에 만든다. 다른 부모는 parent= 로 준다.
- 각 테스트는 트랜잭션 롤백으로 끝나므로 여기서 만든 데이터는 다른 테스트에 남지 않는다.
"""
import datetime
import json

import factory
from django.utils import timezone
from django.utils.text import slugify
from factory.django import DjangoModelFactory, FileField, ImageField
from wagtail.documents import get_document_model
from wagtail.images import get_image_model

from bakerydemo.base.models import People
from bakerydemo.blog.models import BlogPage, BlogPeopleRelationship
from bakerydemo.breads.models import BreadIngredient, BreadPage, BreadType, Country
from bakerydemo.locations.models import LocationOperatingHours, LocationPage

try:  # Wagtail >= 2.? 에서 wagtail.models, 그 전에는 wagtail.core.models
    from wagtail.models import Collection, Page
except ImportError:  # pragma: no cover - 레거시
    from wagtail.core.models import Collection, Page


def demo_page(url_path):
    """데모 사이트의 기존 페이지(예: '/home/breads/')를 특정 클래스로 돌려준다."""
    return Page.objects.get(url_path=url_path).specific


def stream(*blocks):
    """StreamField 원시 값. stream(('heading_block', {...}), ('paragraph_block', '<p>..</p>'))"""
    return json.dumps([{'type': t, 'value': v} for t, v in blocks])


# ---------------------------------------------------------------- 미디어

class ImageFactory(DjangoModelFactory):
    class Meta:
        model = get_image_model()

    title = factory.Sequence(lambda n: f'Test image {n}')
    file = ImageField(width=1200, height=800, color='orange', filename=factory.Sequence(lambda n: f'test-image-{n}.png'))
    collection = factory.LazyFunction(lambda: Collection.get_first_root_node())


class DocumentFactory(DjangoModelFactory):
    class Meta:
        model = get_document_model()

    title = factory.Sequence(lambda n: f'Test document {n}')
    file = FileField(data=b'Bakery price list\n', filename=factory.Sequence(lambda n: f'price-list-{n}.txt'))
    collection = factory.LazyFunction(lambda: Collection.get_first_root_node())


# ---------------------------------------------------------------- 참조 데이터(스니펫)

class CountryFactory(DjangoModelFactory):
    class Meta:
        model = Country
        django_get_or_create = ('title',)

    title = 'Testland'


class BreadTypeFactory(DjangoModelFactory):
    class Meta:
        model = BreadType
        django_get_or_create = ('title',)

    title = 'Test loaf'


class BreadIngredientFactory(DjangoModelFactory):
    class Meta:
        model = BreadIngredient
        django_get_or_create = ('name',)

    name = 'Flour'


class PeopleFactory(DjangoModelFactory):
    class Meta:
        model = People

    first_name = factory.Sequence(lambda n: f'Baker{n}')
    last_name = 'Tester'
    job_title = 'Pastry Chef'
    image = factory.SubFactory(ImageFactory)


# ---------------------------------------------------------------- 페이지

class PageFactory(DjangoModelFactory):
    """parent 선언(하위 Factory) 또는 호출 때 준 parent= 아래에 페이지를 만든다."""
    class Meta:
        abstract = True

    parent = None  # 하위 Factory 가 부모 페이지를 고른다. 호출 때 parent= 로 바꿀 수 있다

    title = factory.Sequence(lambda n: f'Test page {n}')
    slug = factory.LazyAttribute(lambda o: slugify(o.title))
    live = True
    first_published_at = factory.LazyFunction(timezone.now)

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        parent = kwargs.pop("parent")
        page = model_class(*args, **kwargs)
        parent.add_child(instance=page)
        return page


class BreadPageFactory(PageFactory):
    class Meta:
        model = BreadPage
        skip_postgeneration_save = True

    parent = factory.LazyFunction(lambda: demo_page('/home/breads/'))
    title = factory.Sequence(lambda n: f'Test bread {n}')
    introduction = 'A bread made for tests.'
    image = factory.SubFactory(ImageFactory)
    origin = factory.SubFactory(CountryFactory)
    bread_type = factory.SubFactory(BreadTypeFactory)

    @factory.post_generation
    def ingredients(page, create, names, **kwargs):
        if names:
            page.ingredients.set([BreadIngredientFactory(name=n) for n in names])
            page.save()


class BlogPageFactory(PageFactory):
    class Meta:
        model = BlogPage
        skip_postgeneration_save = True

    parent = factory.LazyFunction(lambda: demo_page('/home/blog/'))
    title = factory.Sequence(lambda n: f'Test post {n}')
    subtitle = 'A subtitle'
    introduction = 'A post made for tests.'
    image = factory.SubFactory(ImageFactory)
    date_published = factory.LazyFunction(datetime.date.today)

    @factory.post_generation
    def tags(page, create, names, **kwargs):
        if names:
            page.tags.add(*names)
            page.save()

    @factory.post_generation
    def authors(page, create, people, **kwargs):
        for person in people or []:
            BlogPeopleRelationship.objects.create(page=page, people=person)


class LocationPageFactory(PageFactory):
    """hours=[('MON', '09:00', '17:00'), ('SUN', None, None, True)] — (요일, 여는 시각, 닫는 시각[, 휴무])"""
    class Meta:
        model = LocationPage
        skip_postgeneration_save = True

    parent = factory.LazyFunction(lambda: demo_page('/home/locations/'))
    title = factory.Sequence(lambda n: f'Test location {n}')
    introduction = 'A location made for tests.'
    image = factory.SubFactory(ImageFactory)
    address = 'Testgata 1\n101 Testvik'
    lat_long = '64.144018, -21.950953'

    @factory.post_generation
    def hours(page, create, rows, **kwargs):
        for i, row in enumerate(rows or []):
            day, opening, closing, *rest = row
            LocationOperatingHours.objects.create(
                location=page, sort_order=i, day=day,
                opening_time=opening, closing_time=closing, closed=bool(rest and rest[0]),
            )
