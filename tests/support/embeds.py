"""oEmbed 로컬 stub — 테스트가 외부 네트워크(YouTube 등)에 나가지 않게 한다(settings/test.py 에서 연결)."""
from wagtail.embeds.finders.base import EmbedFinder

STUB_HTML = '<iframe class="stub-embed" src="{url}"></iframe>'


class StubEmbedFinder(EmbedFinder):
    def __init__(self, **options):
        pass

    def accept(self, url):
        return url.startswith('https://')

    def find_embed(self, url, max_width=None, max_height=None, **kwargs):
        return {
            'title': 'Stub embed',
            'author_name': '',
            'provider_name': 'Stub',
            'type': 'video',
            'thumbnail_url': None,
            'width': 640,
            'height': 360,
            'html': STUB_HTML.format(url=url),
        }
