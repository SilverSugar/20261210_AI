"""사이트맵 /sitemap.xml — 검색엔진이 읽는 외부 연동 출력."""
import xml.etree.ElementTree as ET

import pytest

from tests.support import snapshot
from tests.support.factories import BreadPageFactory

NS = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}


def _entries(client):
    response = client.get('/sitemap.xml')
    root = ET.fromstring(response.content)
    rows = [{'loc': u.findtext('s:loc', namespaces=NS), 'lastmod': u.findtext('s:lastmod', namespaces=NS)}
            for u in root.findall('s:url', NS)]
    return response, rows


@pytest.mark.feature('API-04')
def test_sitemap_lists_all_live_pages_as_baseline(client):
    # Given: 데모 사이트(게시된 페이지 30개)
    # When: 사이트맵을 받는다
    response, rows = _entries(client)
    # Then: XML, 기준점과 같은 주소·수정일 목록
    assert response.status_code == 200
    assert response['Content-Type'].startswith('application/xml')
    snapshot.assert_matches('sitemap/demo', {'count': len(rows), 'urls': rows})


@pytest.mark.feature('API-04')
def test_sitemap_includes_new_live_page_and_skips_drafts(client):
    # Given: 새로 게시한 빵과 초안 빵
    live = BreadPageFactory(title='Sitemap Live Bread')
    BreadPageFactory(title='Sitemap Draft Bread', live=False)
    # When: 사이트맵을 받는다
    _, rows = _entries(client)
    # Then: 게시된 페이지만 들어간다
    locs = [r['loc'] for r in rows]
    assert any(loc.endswith(live.url) for loc in locs)
    assert not any('sitemap-draft-bread' in loc for loc in locs)
