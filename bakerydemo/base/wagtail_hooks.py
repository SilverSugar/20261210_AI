from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet, SnippetViewSetGroup

from bakerydemo.breads.models import Country, BreadIngredient, BreadType
from bakerydemo.base.models import People, FooterText

'''
Admin menus for the bakery's snippets.

Until Wagtail 5.0 these menus were built with wagtail.contrib.modeladmin, which is deprecated
in 5.1 and removed in 6.0. They are now SnippetViewSet / SnippetViewSetGroup, the official
replacement. The models are registered here only (not with @register_snippet on the model),
because a model can be registered as a snippet once: the first registration wins.
The models are still listed under "Snippets" as before.

Since Wagtail 5.0 the admin uses its built-in SVG icons (wagtailfontawesome was removed),
so menu_icon must be one of those names. The public site still loads Font Awesome 4.7
from static/css/font-awesome-4.7.0.min.css for its own templates.
'''


class BreadIngredientViewSet(SnippetViewSet):
    model = BreadIngredient
    search_fields = ['name']


class BreadTypeViewSet(SnippetViewSet):
    model = BreadType
    search_fields = ['title']


class BreadCountryViewSet(SnippetViewSet):
    model = Country
    search_fields = ['title']


class BreadMenuGroup(SnippetViewSetGroup):
    menu_label = 'Bread Categories'
    menu_icon = 'list-ul'
    menu_order = 200  # will put in 3rd place (000 being 1st, 100 2nd)
    items = (BreadIngredientViewSet, BreadTypeViewSet, BreadCountryViewSet)


class PeopleViewSet(SnippetViewSet):
    model = People
    menu_label = 'People'
    icon = 'group'
    list_display = ['first_name', 'last_name', 'job_title', 'thumb_image']
    list_filter = ['job_title']
    # search_fields 를 두지 않는다: People 은 검색 인덱스 모델이라 People.search_fields(이름·직함, 자동완성)로 찾는다.
    # 필드를 지정하면 SQLite 검색 백엔드가 자동완성 검색을 하지 못한다.


class FooterTextViewSet(SnippetViewSet):
    model = FooterText
    search_fields = ['body']


class BakeryMenuGroup(SnippetViewSetGroup):
    menu_label = 'Bakery Misc'
    menu_icon = 'site'
    menu_order = 300  # will put in 4th place (000 being 1st, 100 2nd)
    items = (PeopleViewSet, FooterTextViewSet)


register_snippet(BreadMenuGroup)
register_snippet(BakeryMenuGroup)
