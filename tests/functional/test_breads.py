"""빵: 목록(페이지네이션), 상세."""
import pytest

from tests.support.cases import Case, cases
from tests.support.factories import BreadPageFactory
from tests.support.web import assert_ok, visit

DEMO_BREADS = ['Bolani', 'Black bread', 'Bhakri', 'Bazin', 'Bammy', 'Baguette', 'Bagel', 'Arepa', 'Appam', 'Anpan',
               'Anadama']


@pytest.mark.feature('BREAD-01')
def test_bread_index_lists_demo_breads_newest_first(client):
    # Given: 데모 빵 11개
    # When: 빵 목록을 연다
    screen = visit(client, '/breads/')
    # Then: 게시일 내림차순, 원산지·종류, 한 페이지(번호 1)
    assert_ok(screen)
    assert screen.texts('main h1') == ['Breads']
    assert screen.texts('a.bread-list-item h2') == DEMO_BREADS
    assert screen.texts('a.bread-list-item')[DEMO_BREADS.index('Anpan')] == 'Anpan Origin Japan Type Sweet bun'
    assert screen.texts('ul.pagination li.active') == ['1 (current)']


# 새 빵 2개(가장 최신) + 데모 11개 = 13개 → 12개씩 2쪽
@pytest.mark.feature('BREAD-01')
@cases(
    Case('BREAD-01-normal-first-page', 'normal', given={'page': '1'},
         expect={'count': 12, 'first': 'New bread 2', 'last': 'Anpan', 'current': '1'}),
    Case('BREAD-01-normal-second-page', 'normal', given={'page': '2'},
         expect={'count': 1, 'first': 'Anadama', 'last': 'Anadama', 'current': '2'}),
    Case('BREAD-01-boundary-no-page-param', 'boundary', given={'page': None},
         expect={'count': 12, 'first': 'New bread 2', 'last': 'Anpan', 'current': '1'}),
    Case('BREAD-01-error-not-a-number', 'error', given={'page': 'abc'},
         expect={'count': 12, 'first': 'New bread 2', 'last': 'Anpan', 'current': '1'}),
    Case('BREAD-01-error-beyond-last', 'error', given={'page': '99'},
         expect={'count': 1, 'first': 'Anadama', 'last': 'Anadama', 'current': '2'}),
    Case('BREAD-01-error-zero', 'error', given={'page': '0'},
         expect={'count': 1, 'first': 'Anadama', 'last': 'Anadama', 'current': '2'}),
)
def test_bread_index_paginates_by_twelve(client, case, at_time):
    # Given: 빵 13개(새 빵 2개가 가장 최신)
    with at_time('2030-01-01 10:00'):
        BreadPageFactory(title='New bread 1')
    with at_time('2030-01-02 10:00'):
        BreadPageFactory(title='New bread 2')
    # When: page 값을 주고 목록을 연다
    screen = visit(client, '/breads/', {'page': case.given['page']} if case.given['page'] is not None else None)
    # Then: 12개씩, 잘못된 page 는 첫 쪽, 넘친 page 는 마지막 쪽
    titles = screen.texts('a.bread-list-item h2')
    assert len(titles) == case.expect['count']
    assert (titles[0], titles[-1]) == (case.expect['first'], case.expect['last'])
    assert screen.texts('ul.pagination li.active') == [f'{case.expect["current"]} (current)']


@pytest.mark.feature('BREAD-02')
@cases(
    Case('BREAD-02-normal-demo-bread', 'normal', given={'url': '/breads/anpan/'},
         expect={'title': 'Anpan', 'meta': ['Origin Japan', 'Type Sweet bun']}),
    Case('BREAD-02-normal-with-ingredients', 'normal',
         given={'new': {'title': 'Seed Loaf', 'ingredients': ['Rye flour', 'Sesame']}},
         expect={'title': 'Seed Loaf', 'meta': ['Origin Testland', 'Type Test loaf',
                                                'Ingredients Rye flour Sesame', 'Rye flour', 'Sesame']}),
    Case('BREAD-02-boundary-no-origin-or-type', 'boundary',
         given={'new': {'title': 'Plain Loaf', 'origin': None, 'bread_type': None}},
         expect={'title': 'Plain Loaf', 'meta': []}),
)
def test_bread_detail_shows_origin_type_and_ingredients(client, case):
    # Given: 데모 빵 | 재료가 있는 새 빵 | 원산지·종류가 없는 새 빵
    url = case.given.get('url') or BreadPageFactory(**case.given['new']).url
    # When: 연다
    screen = visit(client, url)
    # Then: 제목, 소개, 이미지, 메타 정보
    assert_ok(screen)
    assert screen.texts('main h1') == [case.expect['title']]
    assert screen.texts('ul.bread-meta li') == case.expect['meta']
