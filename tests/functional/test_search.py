"""검색: 결과, 페이지네이션, 검색어 기록."""
import pytest

from tests.support.cases import Case, cases
from tests.support.factories import BlogPageFactory
from tests.support.observe import search_hits
from tests.support.web import assert_ok, assert_shows, visit


@pytest.mark.feature('SEARCH-01')
@cases(
    # Wagtail 4.1 에서 바뀐 기대값(사용자 승인, agents.md E14): 레거시는 id 가 같은 이미지(39 "Rye Bread")의
    # 인덱스를 빵 페이지(39 Bagel)에 잘못 붙여 Bagel 을 돌려줬다. 본문에 'bread' 가 없는 Bagel 은 결과에서 빠진다.
    Case('SEARCH-01-normal-bread', 'normal', given={'q': 'bread'},
         expect={'links': ['/breads/black-bread/', '/blog/bread-circuses/', '/blog/icelandic-baking/',
                           '/blog/joy-baking-soda/', '/blog/sliced-bread/'],
                 'labels': ['Bread Black bread', 'Blog post: Bread and Circuses']}),
    Case('SEARCH-01-boundary-image-title-not-leaking', 'boundary', given={'q': 'rye'},
         expect={'links': ['/blog/icelandic-baking/', '/blog/sliced-bread/'], 'labels': []}),
    Case('SEARCH-01-normal-yeast', 'normal', given={'q': 'yeast'},
         expect={'links': ['/blog/wild-yeast/'], 'labels': ['Blog post: Tracking Wild Yeast']}),
    Case('SEARCH-01-normal-iceland', 'normal', given={'q': 'iceland'},
         expect={'links': ['/locations/new-york/', '/locations/reykjavik/', '/locations/london/', '/locations/wellington/',
                           '/locations/hofn/', '/locations/akranes/', '/blog/icelandic-baking/'],
                 'labels': ['Location: Hof', 'Location: Reykjavik']}),
    Case('SEARCH-01-normal-case-insensitive', 'normal', given={'q': 'YEAST'},
         expect={'links': ['/blog/wild-yeast/'], 'labels': ['Blog post: Tracking Wild Yeast']}),
    Case('SEARCH-01-boundary-about-page-not-searched', 'boundary', given={'q': 'Torchbox'},
         expect={'links': [], 'message': 'No results found'}),
    Case('SEARCH-01-error-no-match', 'error', given={'q': 'zzzzqqq'}, expect={'links': [], 'message': 'No results found'}),
    Case('SEARCH-01-error-empty-query', 'error', given={'q': ''},
         expect={'links': [], 'message': 'You didn’t search for anything!'}),
    Case('SEARCH-01-error-no-query-param', 'error', given={},
         expect={'links': [], 'message': 'You didn’t search for anything!'}),
)
def test_search_results(client, case):
    # Given: 데모 사이트(DB 검색 백엔드: 블로그·빵·지점만 검색)
    # When: 검색한다
    screen = visit(client, '/search/', case.given)
    # Then: 결과 링크(트리 순서)와 종류 표시 | 안내 문구
    assert_ok(screen)
    assert screen.texts('main h1') == ['Search results']
    assert screen.hrefs('main li a') == case.expect['links']
    for label in case.expect.get('labels', []):
        assert label in screen.texts('main li h4')
    if 'message' in case.expect:
        assert_shows(screen, case.expect['message'])
    if case.expect['links']:
        assert_shows(screen, f'You searched for “{case.given["q"]}”')


# 'zebracrumb' 가 든 새 글 12개 → 10개씩 2쪽
@pytest.mark.feature('SEARCH-02')
@cases(
    Case('SEARCH-02-normal-first-page', 'normal', given={'page': '1'}, expect={'count': 10}),
    Case('SEARCH-02-normal-second-page', 'normal', given={'page': '2'}, expect={'count': 2}),
    Case('SEARCH-02-error-not-a-number', 'error', given={'page': 'abc'}, expect={'count': 10}),
    Case('SEARCH-02-error-beyond-last', 'error', given={'page': '99'}, expect={'count': 2}),
)
def test_search_results_paginate_by_ten(client, case):
    # Given: 검색어가 든 글 12개
    for i in range(12):
        BlogPageFactory(title=f'Zebracrumb {i:02d}', introduction='zebracrumb loaf')
    # When: page 값을 주고 검색한다
    screen = visit(client, '/search/', {'q': 'zebracrumb', 'page': case.given['page']})
    # Then: 10개씩, 잘못된 page 는 첫 쪽, 넘친 page 는 마지막 쪽
    assert len(screen.hrefs('main li a')) == case.expect['count']


@pytest.mark.feature('SEARCH-03')
@cases(
    Case('SEARCH-03-normal-existing-term', 'normal', given={'q': 'chocolate'}, expect={'delta': 1}),
    Case('SEARCH-03-normal-new-term', 'normal', given={'q': 'pumpernickel'}, expect={'delta': 1}),
    Case('SEARCH-03-boundary-term-normalized', 'boundary', given={'q': '  Chocolate '}, expect={'delta': 1, 'term': 'chocolate'}),
    Case('SEARCH-03-error-empty-not-recorded', 'error', given={'q': ''}, expect={'delta': 0}),
)
def test_search_records_query_hits(client, case):
    # Given: 기존 검색어 기록(chocolate 등)
    term = case.expect.get('term', case.given['q'])
    before = search_hits(term) if term.strip() else 0
    # When: 검색한다
    visit(client, '/search/', {'q': case.given['q']})
    # Then: 그 검색어의 hit 가 늘어난다(관리자 검색어 보고서에 보이는 값)
    after = search_hits(term) if term.strip() else 0
    assert after - before == case.expect['delta']
