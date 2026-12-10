"""DB 데이터 보존 — 데모 데이터를 넣은 DB의 논리 스냅샷이 기준점과 같다.

실제 작업본 DB(bakerydemodb)의 업그레이드 전후 비교는 tools/db_snapshot.py 로 같은 스냅샷 함수를 쓴다.
"""
import pytest

from tests.support import snapshot
from tests.support.dbsnapshot import logical_snapshot


@pytest.mark.feature('DATA-01')
def test_demo_data_matches_baseline():
    # Given: 마이그레이션 + load_initial_data 로 만든 DB
    # When: 논리 스냅샷을 뜬다(페이지, 본문 블록, 스니펫, 이미지, 폼 제출, 검색어, 사용자, 권한)
    data = logical_snapshot(include_block_ids=False)
    # Then: 기준점과 같다(새 컬럼은 허용, 기존 값 변경·삭제는 불허)
    assert len(data['page']) == 31
    snapshot.assert_matches('db/demo_data', data)
