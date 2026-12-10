"""테스트 전용 설정 — tests/ 의 회귀 테스트가 쓴다.

원칙: 앱 동작은 base 설정 그대로 두고, 테스트의 독립성·재현성에 필요한 것만 바꾼다.
- 미디어는 세션마다 새 임시 폴더(작업본 media/ 를 건드리지 않는다)
- 메일은 메모리(외부 SMTP 호출 없음)
- oEmbed는 로컬 stub(외부 네트워크 호출 없음)
- 비밀번호 해시는 빠른 것(테스트 속도만, 동작 무관)
"""
import os
import tempfile

from .base import *  # noqa: F403, F401

SECRET_KEY = 'test-only-not-secret'

MEDIA_ROOT = os.environ.get('BAKERYDEMO_TEST_MEDIA_ROOT') or tempfile.mkdtemp(prefix='bakerydemo-test-media-')

EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'

PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

WAGTAILEMBEDS_FINDERS = [{'class': 'tests.support.embeds.StubEmbedFinder'}]

# 디버그 툴바는 개발용 — 테스트 응답 HTML에 끼어들지 않게 뺀다(urls.py 의 import 는 그대로 동작).
MIDDLEWARE = [m for m in MIDDLEWARE if not m.startswith('debug_toolbar')]  # noqa: F405
