"""화면·HTTP 결과 검증 공통 로직.

테스트는 내부 구현이 아니라 브라우저가 받는 것(상태 코드, 리다이렉트, HTML 안의 글자·링크·이미지)만 본다.
"""
import re
from dataclasses import dataclass
from functools import cached_property

from bs4 import BeautifulSoup


def squash(text):
    return re.sub(r'\s+', ' ', text or '').strip()


@dataclass
class Screen:
    """한 번의 요청 결과. 화면에서 관측 가능한 것만 꺼내는 도우미."""
    url: str
    response: object

    @property
    def status(self):
        return self.response.status_code

    @property
    def location(self):
        return self.response.get('Location')

    @cached_property
    def soup(self):
        return BeautifulSoup(self.response.content.decode('utf-8'), 'html.parser')

    @property
    def text(self):
        return squash(self.soup.get_text(' '))

    @property
    def title(self):
        return squash(self.soup.title.get_text()) if self.soup.title else ''

    def texts(self, selector):
        return [squash(el.get_text(' ')) for el in self.soup.select(selector)]

    def hrefs(self, selector='a'):
        return [a.get('href') for a in self.soup.select(selector) if a.get('href') is not None]

    def srcs(self, selector):
        return [el.get('src') for el in self.soup.select(selector) if el.get('src')]

    def attr(self, selector, name):
        el = self.soup.select_one(selector)
        return el.get(name) if el else None


def visit(client, url, data=None, follow=False):
    return Screen(url, client.get(url, data or {}, follow=follow))


def submit(client, url, data, follow=False):
    return Screen(url, client.post(url, data, follow=follow))


def assert_ok(screen):
    assert screen.status == 200, f'{screen.url} → {screen.status}'


def assert_redirects(screen, to, status=None):
    assert screen.status in ((status,) if status else (301, 302)), f'{screen.url} → {screen.status}'
    assert screen.location.endswith(to) or screen.location.split('?')[0].endswith(to), \
        f'{screen.url} → {screen.location} (기대: {to})'


def assert_shows(screen, *texts):
    missing = [t for t in texts if squash(t) not in screen.text]
    assert not missing, f'{screen.url} 화면에 없음: {missing}'


def assert_not_shows(screen, *texts):
    present = [t for t in texts if squash(t) in screen.text]
    assert not present, f'{screen.url} 화면에 있으면 안 됨: {present}'


def assert_links_to(screen, *hrefs, selector='a'):
    found = set(screen.hrefs(selector))
    missing = [h for h in hrefs if h not in found]
    assert not missing, f'{screen.url} 링크 없음: {missing} (있는 링크: {sorted(found)[:30]})'


# 렌디션 URL: /media/images/<원본이름>.<필터>.<확장자> — 같은 이름이 있으면 저장소가 접미사를 붙일 수 있다.
RENDITION_RE = r'^/media/images/[^/]+\.{spec}(?:_[A-Za-z0-9]+)?\.\w+$'


def rendition_pattern(spec):
    return re.compile(RENDITION_RE.format(spec=re.escape(spec)))
