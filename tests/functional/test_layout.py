"""공통 레이아웃: 상단 메뉴, 브레드크럼, 푸터, 공통 자산, 404, 헤더 검색창."""
import re
from pathlib import PurePosixPath

import pytest
from django.contrib.staticfiles import finders

from tests.support.cases import Case, cases, expand
from tests.support.factories import BreadPageFactory
from tests.support.web import assert_ok, assert_redirects, assert_shows, visit

MENU = [('Breads', '/breads/'), ('Locations', '/locations/'), ('Blog', '/blog/'),
        ('Gallery', '/gallery/'), ('Contact Us', '/contact-us/'), ('About', '/about/')]
PAGES = ['/', '/breads/', '/breads/anpan/', '/blog/', '/blog/wild-yeast/', '/locations/', '/locations/reykjavik/',
         '/gallery/', '/contact-us/', '/about/', '/search/?q=bread']


def menu_items(screen):
    return [(li.a.get_text(strip=True), li.a.get('href')) for li in screen.soup.select('#main-navigation > ul > li')]


def menu_item(screen, title):
    for li in screen.soup.select('#main-navigation > ul > li'):
        if li.a.get_text(strip=True) == title:
            return li
    raise AssertionError(f'메뉴에 {title} 없음')


@pytest.mark.feature('LAYOUT-01')
@cases(
    Case('LAYOUT-01-normal-home', 'normal', given={'url': '/'}, expect={'active': None}),
    Case('LAYOUT-01-normal-section', 'normal', given={'url': '/breads/'}, expect={'active': 'Breads'}),
    Case('LAYOUT-01-normal-descendant', 'normal', given={'url': '/blog/wild-yeast/'}, expect={'active': 'Blog'}),
    Case('LAYOUT-01-boundary-search-page', 'boundary', given={'url': '/search/?q=x'}, expect={'active': None}),
)
def test_top_menu_lists_menu_pages_and_marks_current_section(client, case):
    # Given: 데모 사이트(메뉴 표시 페이지 6개)
    # When: 페이지를 연다
    screen = visit(client, case.given['url'])
    # Then: 메뉴 6개가 트리 순서로, 현재 구역만 active
    assert_ok(screen)
    assert menu_items(screen) == MENU
    active = [t for t, _ in MENU if 'active' in menu_item(screen, t).get('class', [])]
    assert active == ([case.expect['active']] if case.expect['active'] else [])


@pytest.mark.feature('LAYOUT-01')
@cases(
    Case('LAYOUT-01-normal-no-dropdown-by-default', 'normal', given={'child': None}, expect={'dropdown': False}),
    Case('LAYOUT-01-boundary-child-in-menu', 'boundary', given={'child': {'live': True}}, expect={'dropdown': True}),
    Case('LAYOUT-01-error-draft-child-hidden', 'error', given={'child': {'live': False}}, expect={'dropdown': False}),
)
def test_top_menu_dropdown_shows_live_children_in_menu(client, case):
    # Given: 빵 구역 아래에 메뉴 표시 하위 페이지가 (없다 | 게시됐다 | 초안이다)
    child = BreadPageFactory(title='Menu Child Bread', show_in_menus=True, **case.given['child']) \
        if case.given['child'] else None
    # When: 홈을 연다
    screen = visit(client, '/')
    # Then: 게시된 하위 메뉴가 있을 때만 드롭다운에 보인다
    li = menu_item(screen, 'Breads')
    assert ('has-submenu' in li.get('class', [])) is case.expect['dropdown']
    dropdown_links = [a.get('href') for a in li.select('ul a')]
    assert (child is not None and child.url in dropdown_links) is case.expect['dropdown']


@pytest.mark.feature('LAYOUT-02')
@cases(
    Case('LAYOUT-02-boundary-home-has-none', 'boundary', given={'url': '/'}, expect={'crumbs': [], 'links': []}),
    Case('LAYOUT-02-normal-section', 'normal', given={'url': '/breads/'},
         expect={'crumbs': ['Home', 'Breads'], 'links': ['/']}),
    Case('LAYOUT-02-normal-detail', 'normal', given={'url': '/breads/anpan/'},
         expect={'crumbs': ['Home', 'Breads', 'Anpan'], 'links': ['/', '/breads/']}),
    Case('LAYOUT-02-boundary-non-page-view', 'boundary', given={'url': '/search/?q=x'}, expect={'crumbs': [], 'links': []}),
)
def test_breadcrumbs_show_ancestors_with_links(client, case):
    # Given: 데모 사이트
    # When: 페이지를 연다
    screen = visit(client, case.given['url'])
    # Then: 홈 아이콘 → 조상 링크 → 현재 페이지(링크 없음)
    assert screen.texts('ol.breadcrumb > li') == case.expect['crumbs']
    assert screen.hrefs('ol.breadcrumb a') == case.expect['links']
    if case.expect['crumbs']:
        home = screen.soup.select_one('ol.breadcrumb a[href="/"]')
        assert home.select_one('i, svg') is not None, '홈 아이콘이 없다'


@pytest.mark.feature('LAYOUT-03')
@cases(expand('LAYOUT-03', 'normal', 'url', ['/', '/blog/wild-yeast/', '/contact-us/']))
def test_footer_shows_footer_text_and_social_links_with_icons(client, case):
    # Given: FooterText 스니펫이 하나 있다
    # When: 아무 페이지나 연다
    screen = visit(client, case.given['url'])
    # Then: 푸터 문구와 아이콘 링크 3개
    footer = screen.soup.select_one('footer')
    assert 'Copyright The Wagtail Bakery , 2019. All rights reserved.' in screen.texts('footer')[0]
    links = ['https://github.com/wagtail/wagtail', 'https://twitter.com/wagtailcms', 'https://wagtail.org/']
    assert [a.get('href') for a in footer.select('a')] == links
    for a in footer.select('a'):
        assert a.select_one('i, svg') is not None, f'{a.get("href")} 아이콘 없음'


def _local_assets(screen):
    css = [l.get('href') for l in screen.soup.select('link[rel=stylesheet]')]
    js = screen.srcs('script[src]')
    return [u for u in css + js if u.startswith('/static/')], css, js


def _static_path(url):
    return url[len('/static/'):].split('?')[0].split('#')[0]


@pytest.mark.feature('LAYOUT-04')
@cases(expand('LAYOUT-04', 'normal', 'url', PAGES))
def test_every_page_links_css_js_that_exist(client, case):
    # Given: 정적 파일(static) 묶음
    # When: 페이지를 연다
    screen = visit(client, case.given['url'])
    assets, css, js = _local_assets(screen)
    # Then: Bootstrap·테마 CSS·아이콘 폰트 CSS·jQuery·Bootstrap JS 가 연결되고, 연결된 파일이 모두 실제로 있다
    assert any('bootstrap' in u for u in css) and any(u.endswith('main.css') for u in css)
    assert any(re.search(r'font-?awesome', u) for u in css), '아이콘 폰트(Font Awesome) CSS 없음'
    assert any('jquery' in u for u in js) and any('bootstrap' in u for u in js)
    missing = [u for u in assets if not finders.find(_static_path(u))]
    assert not missing, f'없는 정적 파일: {missing}'


@pytest.mark.feature('LAYOUT-04')
def test_webfonts_and_icon_fonts_referenced_by_css_exist(client):
    # Given: 홈이 연결한 CSS
    assets, _, _ = _local_assets(visit(client, '/'))
    missing = []
    # When: CSS 안의 url(...) 을 따라간다
    for url in (u for u in assets if u.endswith('.css')):
        rel = _static_path(url)
        with open(finders.find(rel), encoding='utf-8', errors='replace') as f:
            text = f.read()
        for ref in re.findall(r'url\(\s*[\'"]?([^\'")]+)', text):
            if ref.startswith(('data:', 'http:', 'https:', '//', '#')):
                continue
            target = str(PurePosixPath(rel).parent / ref.split('?')[0].split('#')[0])
            parts = []
            for p in target.split('/'):
                parts = parts[:-1] if p == '..' else parts + ([p] if p not in ('.', '') else [])
            if not finders.find('/'.join(parts)):
                missing.append(f'{rel} → {ref}')
    # Then: 웹폰트·아이콘 폰트 파일이 모두 있다
    assert not missing, f'CSS가 가리키는 파일이 없다: {missing[:10]}'


@pytest.mark.feature('LAYOUT-05')
@cases(
    Case('LAYOUT-05-error-unknown-top', 'error', given={'url': '/no-such-page/'}),
    Case('LAYOUT-05-error-unknown-child', 'error', given={'url': '/breads/no-such-bread/'}),
    Case('LAYOUT-05-error-unknown-blog-route', 'error', given={'url': '/blog/tags/yeast/extra/'}),
)
def test_unknown_address_shows_404_page(client, case):
    # Given: 데모 사이트
    # When: 없는 주소를 연다
    screen = visit(client, case.given['url'])
    # Then: 404 와 안내 문구(사이트 레이아웃 안에서)
    assert screen.status == 404
    assert_shows(screen, 'Page not found', 'Sorry, this page could not be found.')
    assert menu_items(screen) == MENU


@pytest.mark.feature('LAYOUT-06')
def test_header_search_box_submits_q_to_search(client):
    # Given: 아무 페이지의 헤더 검색창
    form = visit(client, '/').soup.select_one('form.search')
    assert form.get('action') == '/search' and form.get('method') == 'get'
    assert form.select_one('input[name=q]') is not None
    # When: 검색어를 넣고 제출한다(브라우저처럼 form action 으로 GET)
    screen = visit(client, '/search', {'q': 'yeast'})
    # Then: /search/ 로 옮겨 가 결과를 보여 준다
    assert_redirects(screen, '/search/', status=301)
    assert screen.location.endswith('?q=yeast')
    result = visit(client, screen.location)
    assert_ok(result)
    assert result.hrefs('main a') == ['/blog/wild-yeast/']
