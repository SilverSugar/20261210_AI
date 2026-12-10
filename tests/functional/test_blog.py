"""블로그: 목록, 글, 태그 경로."""
import datetime

import pytest

from tests.support.cases import Case, cases
from tests.support.factories import BlogPageFactory, PeopleFactory
from tests.support.web import assert_ok, assert_redirects, assert_shows, visit

POSTS_BY_DATE = ['The Great Icelandic Baking Show', 'Desserts with Benefits', 'Bread and Circuses',
                 'The Joy of (Baking) Soda', 'The Greatest Thing Since Sliced Bread', 'Tracking Wild Yeast']
TAG_LINKS = ['/blog/tags/baking', '/blog/tags/dessert', '/blog/tags/fermentation', '/blog/tags/fire',
             '/blog/tags/grain', '/blog/tags/sandwich', '/blog/tags/soda', '/blog/tags/yeast']


@pytest.mark.feature('BLOG-01')
@cases(
    Case('BLOG-01-normal-demo-posts', 'normal', given={'new': None}, expect={'titles': POSTS_BY_DATE}),
    Case('BLOG-01-boundary-newest-post-first', 'boundary', given={'new': {'live': True}},
         expect={'titles': ['Fresh Post'] + POSTS_BY_DATE}),
    Case('BLOG-01-error-draft-not-listed', 'error', given={'new': {'live': False}}, expect={'titles': POSTS_BY_DATE}),
)
def test_blog_index_lists_live_posts_newest_first(client, case):
    # Given: 데모 글 6개(+ 오늘 날짜의 새 글이 게시됨 | 초안)
    if case.given['new']:
        BlogPageFactory(title='Fresh Post', date_published=datetime.date(2030, 1, 1), **case.given['new'])
    # When: 블로그 목록을 연다
    screen = visit(client, '/blog/')
    # Then: 게시된 글만 게시일 내림차순, 태그 목록
    assert_ok(screen)
    assert screen.texts('h2.blog-list-title') == case.expect['titles']
    assert screen.hrefs('ul.blog-tags a') == TAG_LINKS


@pytest.mark.feature('BLOG-01')
def test_blog_index_item_shows_intro_date_and_authors(client):
    # Given: 데모 글
    # When: 블로그 목록을 연다
    items = visit(client, '/blog/').texts('li.blog-list-item')
    # Then: 첫 글 카드에 요약, 게시일, 작성자
    assert items[0].startswith('The Great Icelandic Baking Show Nordic bread culture has existed in Denmark')
    assert 'March 21, 2019 by' in items[0]
    assert 'Feb. 24, 2019 by Olivia Ava' in items[1]


@pytest.mark.feature('BLOG-02')
def test_blog_post_shows_author_date_body_and_tag_links(client):
    # Given: 데모 글 Tracking Wild Yeast
    # When: 연다
    screen = visit(client, '/blog/wild-yeast/')
    # Then: 제목, 부제, 작성자, 게시일, 본문, 태그 링크
    assert_ok(screen)
    assert_shows(screen, 'Tracking Wild Yeast', 'The art of cultivating yeast', 'Roberta Johnson', 'Jan. 12, 2019',
                 'Yeasts are eukaryotic, single-celled microorganisms')
    assert screen.hrefs('main a') == ['/blog/tags/yeast', '/blog/tags/fermentation']


@pytest.mark.feature('BLOG-02')
@cases(
    Case('BLOG-02-normal-two-authors', 'normal', given={'authors': 2}, expect={'authors': 2}),
    Case('BLOG-02-boundary-no-author', 'boundary', given={'authors': 0}, expect={'authors': 0}),
)
def test_blog_post_lists_each_author_with_avatar(client, case):
    # Given: 작성자 N명이 붙은 새 글
    people = PeopleFactory.create_batch(case.given['authors'])
    post = BlogPageFactory(authors=people)
    # When: 연다
    screen = visit(client, post.url)
    # Then: 작성자마다 아바타와 이름
    authors = screen.soup.select('.author')
    assert len(authors) == case.expect['authors']
    for person, el in zip(people, authors):
        assert f'{person.first_name} {person.last_name}' in el.get_text()
        assert el.select_one('img') is not None


@pytest.mark.feature('BLOG-03')
@cases(
    Case('BLOG-03-normal-tag-archive', 'normal', given={'url': '/blog/tags/yeast/'},
         expect={'status': 200, 'titles': ['Tracking Wild Yeast', 'Bread and Circuses', 'The Joy of (Baking) Soda'],
                 'heading': 'Viewing all blog posts by yeast'}),
    Case('BLOG-03-boundary-tag-link-without-slash', 'boundary', given={'url': '/blog/tags/baking'},
         expect={'status': 301, 'to': '/blog/tags/baking/'}),
    Case('BLOG-03-boundary-tags-root', 'boundary', given={'url': '/blog/tags/'},
         expect={'status': 302, 'to': '/blog/', 'message': None}),
    Case('BLOG-03-error-unknown-tag', 'error', given={'url': '/blog/tags/nope/'},
         expect={'status': 302, 'to': '/blog/', 'message': 'There are no blog posts tagged with "nope"'}),
)
def test_blog_tag_routes(client, case):
    # Given: 태그가 붙은 데모 글
    # When: 태그 경로를 연다
    screen = visit(client, case.given['url'])
    # Then: 태그 글 목록 | 슬래시 붙이기 | 목록으로 되돌림(+ 안내 메시지)
    assert screen.status == case.expect['status']
    if screen.status == 200:
        assert_shows(screen, case.expect['heading'])
        assert screen.texts('h2.blog-list-title') == case.expect['titles']
        return
    assert_redirects(screen, case.expect['to'], status=case.expect['status'])
    if 'message' in case.expect:
        landing = visit(client, screen.location)
        expected = [case.expect['message']] if case.expect['message'] else []
        assert landing.texts('ul.messages li') == expected


@pytest.mark.feature('BLOG-03')
def test_new_tag_appears_in_tag_list_and_archive(client):
    # Given: 새 태그 'sourdough' 가 붙은 새 글
    BlogPageFactory(title='Sourdough Notes', tags=['sourdough'])
    # When: 목록과 태그 경로를 연다
    index = visit(client, '/blog/')
    archive = visit(client, '/blog/tags/sourdough/')
    # Then: 태그 목록에 생기고, 태그 경로에서 그 글만 보인다
    assert '/blog/tags/sourdough' in index.hrefs('ul.blog-tags a')
    assert archive.texts('h2.blog-list-title') == ['Sourdough Notes']
