"""외부 연동 API(/api/v2/) — 기준점 응답 스냅샷과 비교한다(새 키 추가만 허용, tests/support/snapshot.py)."""
import json

import pytest

from tests.support import snapshot
from tests.support.cases import Case, cases
from tests.support.factories import DocumentFactory


def _call(client, path):
    response = client.get(path, HTTP_ACCEPT='application/json')
    body = json.loads(response.content.decode('utf-8')) if response.content else None
    return {'status': response.status_code, 'location': response.get('Location'), 'body': body}


@pytest.mark.feature('API-01')
@cases(
    Case('API-01-normal-list-default', 'normal', given={'path': '/api/v2/pages/'}),
    Case('API-01-normal-list-all', 'normal', given={'path': '/api/v2/pages/?limit=50'}),
    Case('API-01-normal-filter-type', 'normal', given={'path': '/api/v2/pages/?type=blog.BlogPage'}),
    Case('API-01-normal-filter-type-fields', 'normal',
         given={'path': '/api/v2/pages/?type=locations.LocationPage&fields=title,slug&order=title'}),
    Case('API-01-normal-child-of', 'normal', given={'path': '/api/v2/pages/?child_of=3&order=-title&limit=5'}),
    Case('API-01-normal-descendant-of', 'normal', given={'path': '/api/v2/pages/?descendant_of=61'}),
    Case('API-01-normal-search', 'normal', given={'path': '/api/v2/pages/?search=yeast'}),
    Case('API-01-normal-offset', 'normal', given={'path': '/api/v2/pages/?offset=25&limit=10'}),
    Case('API-01-normal-detail-home', 'normal', given={'path': '/api/v2/pages/60/'}),
    Case('API-01-normal-detail-blog', 'normal', given={'path': '/api/v2/pages/62/'}),
    Case('API-01-normal-detail-bread', 'normal', given={'path': '/api/v2/pages/35/'}),
    Case('API-01-normal-detail-location', 'normal', given={'path': '/api/v2/pages/65/'}),
    Case('API-01-normal-find-by-path', 'normal', given={'path': '/api/v2/pages/find/?html_path=/blog/'}),
    Case('API-01-boundary-limit-zero', 'boundary', given={'path': '/api/v2/pages/?limit=0'}),
    Case('API-01-boundary-offset-past-end', 'boundary', given={'path': '/api/v2/pages/?offset=999'}),
    Case('API-01-error-unknown-id', 'error', given={'path': '/api/v2/pages/9999/'}),
    Case('API-01-error-unknown-type', 'error', given={'path': '/api/v2/pages/?type=nope.Nope'}),
    Case('API-01-error-bad-limit', 'error', given={'path': '/api/v2/pages/?limit=abc'}),
    Case('API-01-error-limit-over-max', 'error', given={'path': '/api/v2/pages/?limit=1000'}),
    Case('API-01-error-unknown-field', 'error', given={'path': '/api/v2/pages/?fields=nope'}),
    Case('API-01-error-find-unknown-path', 'error', given={'path': '/api/v2/pages/find/?html_path=/nope/'}),
)
def test_pages_api_matches_baseline(client, case):
    # Given: 데모 사이트
    # When: Pages API 를 부른다
    result = _call(client, case.given['path'])
    # Then: 기준점 응답과 같다(상태 코드, 리다이렉트, 본문)
    snapshot.assert_matches(f'api/{case.id}', result)


@pytest.mark.feature('API-02')
@cases(
    Case('API-02-normal-list-all', 'normal', given={'path': '/api/v2/images/?limit=50'}),
    Case('API-02-normal-detail', 'normal', given={'path': '/api/v2/images/9/'}),
    Case('API-02-normal-search', 'normal', given={'path': '/api/v2/images/?search=bread'}),
    Case('API-02-error-unknown-id', 'error', given={'path': '/api/v2/images/9999/'}),
)
def test_images_api_matches_baseline(client, case):
    # Given: 데모 이미지 37개
    # When: Images API 를 부른다
    result = _call(client, case.given['path'])
    # Then: 기준점 응답과 같다
    snapshot.assert_matches(f'api/{case.id}', result)


@pytest.mark.feature('API-03')
@cases(
    Case('API-03-boundary-empty-list', 'boundary', given={'path': '/api/v2/documents/', 'doc': False}),
    Case('API-03-normal-list-with-document', 'normal', given={'path': '/api/v2/documents/', 'doc': True}),
    Case('API-03-normal-detail', 'normal', given={'path': '/api/v2/documents/{id}/', 'doc': True}),
    Case('API-03-error-unknown-id', 'error', given={'path': '/api/v2/documents/9999/', 'doc': False}),
)
def test_documents_api_matches_baseline(client, case):
    # Given: 문서 없음 | 문서 1개(제목 고정)
    doc = DocumentFactory(title='Price list') if case.given['doc'] else None
    # When: Documents API 를 부른다
    result = _call(client, case.given['path'].format(id=doc.pk if doc else 0))
    # Then: 기준점 응답과 같다(테스트마다 바뀌는 문서 id·파일명은 자리표시로 바꿔 비교)
    if doc:
        text = json.dumps(result).replace(f'/documents/{doc.pk}/{doc.filename}', '/documents/<id>/<file>')
        text = text.replace(f'"id": {doc.pk},', '"id": "<id>",')
        result = json.loads(text)
    snapshot.assert_matches(f'api/{case.id}', result)
