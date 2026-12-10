"""홈, 일반 페이지, 본문 블록, 갤러리, 이미지 렌디션, 문서 다운로드."""
import os
import re

import pytest
from PIL import Image as PILImage

from tests.support.cases import Case, cases
from tests.support.factories import (
    BlogPageFactory, BreadPageFactory, DocumentFactory, ImageFactory, demo_page, stream,
)
from tests.support.observe import media_file
from tests.support.web import assert_ok, assert_shows, rendition_pattern, visit

FEATURED = {
    1: ['/breads/anadama-bread/', '/breads/anpan/', '/breads/appam-hoppers/', '/breads/arepa/'],
    2: ['/locations/new-york/', '/locations/reykjavik/', '/locations/london/'],
    3: ['/blog/wild-yeast/', '/blog/bread-circuses/', '/blog/icelandic-baking/', '/blog/joy-baking-soda/',
        '/blog/sliced-bread/', '/blog/desserts-benefits/'],
}


def _internal_links(screen):
    seen = []
    for href in screen.hrefs('main a'):
        if href.startswith('/') and href not in seen:
            seen.append(href)
    return seen


@pytest.mark.feature('HOME-01')
@cases(
    Case('HOME-01-normal-demo-data', 'normal', given={'extra_breads': 0}, expect={'featured': FEATURED}),
    Case('HOME-01-boundary-more-children-than-slots', 'boundary', given={'extra_breads': 2},
         expect={'featured': FEATURED}),
)
def test_home_shows_hero_promo_and_featured_sections(client, case):
    # Given: 데모 홈(+ 추천 구역 1 에 자식이 더 있을 수 있다)
    BreadPageFactory.create_batch(case.given['extra_breads'])
    # When: 홈을 연다
    screen = visit(client, '/')
    # Then: 히어로, CTA, 프로모, 추천 구역(빵 4 · 지점 3 · 블로그 6, 트리 순서)
    assert_ok(screen)
    assert screen.texts('main h1') == ['Welcome to the Wagtail Bakery!']
    assert_shows(screen, 'A sample site designed to demonstrate the capabilities of the Wagtail',
                 'Learn more about Wagtail', 'Our most excellent bread', 'is a staple food prepared from a dough')
    assert screen.texts('main h2') == ['Breads', 'Locations', 'Blog']
    featured = case.expect['featured']
    assert _internal_links(screen) == ['/about/'] + featured[1] + featured[2] + featured[3]


@pytest.mark.feature('PAGE-01')
def test_about_page_shows_body(client):
    # Given: About 일반 페이지
    # When: 연다
    screen = visit(client, '/about/')
    # Then: 제목, 본문 제목·문단·링크
    assert_ok(screen)
    assert screen.texts('main h1') == ['About']
    assert 'Welcome to the Wagtail Demo Site!' in screen.texts('main h2')
    assert screen.hrefs('main a') == ['https://torchbox.com/blog/rich-text-fields-and-faster-horses/',
                                      'https://docs.wagtail.org/en/stable/getting_started/index.html']


@pytest.mark.feature('STREAM-01')
@cases(
    Case('STREAM-01-normal-heading-h2', 'normal', given={'block': ('heading_block', {'heading_text': 'Rye', 'size': 'h2'})},
         expect={'selector': 'h2', 'text': 'Rye'}),
    Case('STREAM-01-normal-heading-h3', 'normal', given={'block': ('heading_block', {'heading_text': 'Rye', 'size': 'h3'})},
         expect={'selector': 'h3', 'text': 'Rye'}),
    Case('STREAM-01-normal-heading-h4', 'normal', given={'block': ('heading_block', {'heading_text': 'Rye', 'size': 'h4'})},
         expect={'selector': 'h4', 'text': 'Rye'}),
    Case('STREAM-01-boundary-heading-no-size', 'boundary',
         given={'block': ('heading_block', {'heading_text': 'Hidden rye', 'size': ''})},
         expect={'absent': 'Hidden rye'}),
    Case('STREAM-01-normal-paragraph', 'normal', given={'block': ('paragraph_block', '<p>Crust <b>matters</b></p>')},
         expect={'selector': 'p b', 'text': 'matters'}),
    Case('STREAM-01-normal-quote', 'normal',
         given={'block': ('block_quote', {'text': 'Knead slowly.', 'attribute_name': 'Mary Berry'})},
         expect={'selector': 'blockquote', 'text': 'Knead slowly. Mary Berry'}),
    Case('STREAM-01-normal-image', 'normal',
         given={'block': ('image_block', {'image': 'NEW', 'caption': 'Crumb', 'attribution': 'Baker'})},
         expect={'selector': 'figure figcaption', 'text': 'Crumb - Baker', 'img_spec': 'fill-600x600'}),
    Case('STREAM-01-normal-embed', 'normal',
         given={'block': ('embed_block', 'https://www.youtube.com/watch?v=SGJFWirQ3ks')},
         expect={'selector': 'iframe.stub-embed', 'src': 'https://www.youtube.com/watch?v=SGJFWirQ3ks'}),
)
def test_body_blocks_render(client, case):
    # Given: 본문에 블록 하나가 든 블로그 글
    block_type, value = case.given['block']
    if isinstance(value, dict) and value.get('image') == 'NEW':
        value = dict(value, image=ImageFactory().pk)
    post = BlogPageFactory(body=stream((block_type, value)))
    # When: 글을 연다
    screen = visit(client, post.url)
    # Then: 블록이 정해진 마크업으로 보인다
    assert_ok(screen)
    body = screen.soup.select_one('main')
    if 'absent' in case.expect:
        assert case.expect['absent'] not in screen.text
        return
    found = [el for el in body.select(case.expect['selector'])]
    assert found, f'{case.expect["selector"]} 없음'
    if 'text' in case.expect:
        assert case.expect['text'] in [re.sub(r'\s+', ' ', el.get_text(' ')).strip() for el in found]
    if 'src' in case.expect:
        assert found[0].get('src') == case.expect['src']
    if 'img_spec' in case.expect:
        srcs = [img.get('src') for img in body.select('figure img')]
        assert any(rendition_pattern(case.expect['img_spec']).match(s) for s in srcs), srcs


@pytest.mark.feature('GALLERY-01')
@cases(
    Case('GALLERY-01-normal-demo-collection', 'normal', given={'add': None}, expect={'count': 11, 'new_shown': False}),
    Case('GALLERY-01-boundary-image-added-to-collection', 'boundary', given={'add': 'gallery'},
         expect={'count': 12, 'new_shown': True}),
    Case('GALLERY-01-error-image-in-other-collection', 'error', given={'add': 'root'},
         expect={'count': 11, 'new_shown': False}),
)
def test_gallery_shows_images_of_selected_collection(client, case):
    # Given: 갤러리 페이지가 고른 컬렉션(+ 새 이미지가 그 컬렉션 | 다른 컬렉션에 있다)
    gallery = demo_page('/home/gallery/')
    if case.given['add'] == 'gallery':
        ImageFactory(title='Fresh sourdough', collection=gallery.collection)
    elif case.given['add'] == 'root':
        ImageFactory(title='Fresh sourdough')
    # When: 갤러리를 연다
    screen = visit(client, '/gallery/')
    # Then: 그 컬렉션의 이미지만 285x200 썸네일 + 제목으로
    assert_ok(screen)
    assert_shows(screen, 'Some of our best-baked images, from around the world.')
    figures = screen.soup.select('figure.gallery-figure')
    assert len(figures) == case.expect['count']
    assert screen.texts('figure.gallery-figure figcaption')[:3] == ['Breads 1', 'Breads 2', 'Breads 3']
    assert ('Fresh sourdough' in screen.texts('figure.gallery-figure figcaption')) is case.expect['new_shown']
    assert all(rendition_pattern('fill-285x200-c100').match(s) for s in screen.srcs('figure.gallery-figure img'))


@pytest.mark.feature('MEDIA-01')
@cases(
    Case('MEDIA-01-normal-home-promo', 'normal', given={'url': '/', 'selector': '.promo figure img'},
         expect={'spec': 'fill-200x200-c100', 'size': (200, 200)}),
    Case('MEDIA-01-normal-home-featured', 'normal', given={'url': '/', 'selector': '.feature-1 figure img'},
         expect={'spec': 'fill-180x140-c100', 'size': (180, 140)}),
    Case('MEDIA-01-normal-home-featured-2', 'normal', given={'url': '/', 'selector': '.feature-2 figure img'},
         expect={'spec': 'fill-430x210-c100', 'size': (430, 210)}),
    Case('MEDIA-01-normal-home-featured-3', 'normal', given={'url': '/', 'selector': '.feature-3 figure img'},
         expect={'spec': 'fill-430x254-c100', 'size': (430, 254)}),
    Case('MEDIA-01-normal-bread-list', 'normal', given={'url': '/breads/', 'selector': 'main a img'},
         expect={'spec': 'fill-180x180-c100', 'size': (180, 180)}),
    Case('MEDIA-01-normal-blog-list', 'normal', given={'url': '/blog/', 'selector': 'li.blog-list-item img'},
         expect={'spec': 'fill-850x450-c50', 'size': (850, 450)}),
    Case('MEDIA-01-normal-location-list', 'normal', given={'url': '/locations/', 'selector': 'main a img'},
         expect={'spec': 'fill-660x270-c75', 'size': (660, 270)}),
    Case('MEDIA-01-normal-bread-detail', 'normal', given={'url': '/breads/anpan/', 'selector': 'main figure img'},
         expect={'spec': 'width-500', 'size': (500, None)}),
    Case('MEDIA-01-normal-gallery', 'normal', given={'url': '/gallery/', 'selector': 'figure.gallery-figure img'},
         expect={'spec': 'fill-285x200-c100', 'size': (285, 200)}),
)
def test_image_renditions_are_generated_to_spec(client, case):
    # Given: 원본 이미지가 든 데모 사이트
    # When: 이미지가 있는 화면을 연다
    screen = visit(client, case.given['url'])
    srcs = screen.srcs(case.given['selector'])
    # Then: 필터 규격의 렌디션 URL, 실제 파일, 규격대로의 크기
    assert srcs, f'{case.given["selector"]} 이미지 없음'
    width, height = case.expect['size']
    for src in srcs:
        assert rendition_pattern(case.expect['spec']).match(src), src
        path = media_file(src)
        assert os.path.exists(path), f'렌디션 파일 없음: {src}'
        with PILImage.open(path) as img:
            assert img.width == width and (height is None or img.height == height), (src, img.size)


@pytest.mark.feature('MEDIA-01')
@cases(Case('MEDIA-01-normal-hero-background', 'normal', given={'url': '/blog/wild-yeast/'},
            expect={'spec': 'fill-1920x600'}))
def test_hero_background_uses_wide_rendition(client, case):
    # Given: 히어로 이미지가 있는 블로그 글
    # When: 연다
    screen = visit(client, case.given['url'])
    # Then: 배경 이미지 style 에 1920x600 렌디션
    styles = ' '.join(el.get('style', '') for el in screen.soup.select('[style*=background-image]'))
    urls = re.findall(r"url\('([^']+)'\)", styles)
    assert urls and all(rendition_pattern(case.expect['spec']).match(u) for u in urls), urls


@pytest.mark.feature('MEDIA-02')
@cases(
    Case('MEDIA-02-normal-download', 'normal', given={'path': 'self'}, expect={'status': 200}),
    Case('MEDIA-02-error-wrong-filename', 'error', given={'path': 'wrong-name'}, expect={'status': 404}),
    Case('MEDIA-02-error-unknown-id', 'error', given={'path': 'unknown-id'}, expect={'status': 404}),
)
def test_document_download(client, case):
    # Given: 업로드된 문서
    doc = DocumentFactory(file__data=b'Bakery price list\n')
    url = {'self': doc.url, 'wrong-name': f'/documents/{doc.pk}/other-name.txt',
           'unknown-id': f'/documents/999999/{doc.filename}'}[case.given['path']]
    # When: 문서 주소를 연다
    response = client.get(url)
    # Then: 첨부 파일로 그대로 내려받는다 | 404
    assert response.status_code == case.expect['status']
    if case.expect['status'] == 200:
        assert url == f'/documents/{doc.pk}/{doc.filename}'
        assert b''.join(response.streaming_content) == b'Bakery price list\n'
        assert response['Content-Disposition'].startswith('attachment')
        assert doc.filename in response['Content-Disposition']
