"""공통 Fixture·수집 규칙.

Fixture 기준
- 데모 데이터: 세션마다 한 번, 실제 운영 명령(load_initial_data)으로 빈 테스트 DB에 넣는다 → 화면이 실제 사이트와 같다.
- 독립성: 기능 테스트는 자동으로 django_db(트랜잭션 롤백)를 받는다. 한 테스트가 만든 데이터·변경은 다음 테스트에 남지 않는다.
- 미디어: settings/test.py 가 세션별 임시 폴더를 쓰고, 세션이 끝나면 지운다.
- 시간: 영업 중 여부처럼 '지금'에 따라 달라지는 동작은 at_time 으로 시각을 고정한다.

수집 규칙(하네스)
- 모든 테스트는 @pytest.mark.feature("<기능 ID>") 를 가져야 하고, ID 는 tests/features.json 에 있어야 한다.
- Case 파라미터의 id 는 그 테스트의 기능 ID 로 시작해야 하고 스위트 전체에서 유일해야 한다.
- --feature=A-01,B-02 : 그 기능의 테스트만 실행(tools/impact.py 가 쓴다). 하네스(HARNESS-01)는 늘 함께 돈다.
"""
import shutil

import pytest
from django.conf import settings
from django.core.management import call_command

from tests.support import registry, snapshot
from tests.support.cases import Case


def pytest_addoption(parser):
    group = parser.getgroup('bakerydemo')
    group.addoption('--feature', default='', help='쉼표로 구분한 기능 ID 만 실행 (예: BLOG-01,BREAD-01)')
    group.addoption('--also', action='append', default=[], help='--feature 와 상관없이 함께 실행할 테스트 파일')
    group.addoption('--snapshot-update', action='store_true', help='기준점 스냅샷을 다시 저장한다(기준점에서만)')


def pytest_configure(config):
    snapshot.UPDATE = config.getoption('--snapshot-update')


def _item_features(item):
    ids = set()
    for mark in item.iter_markers('feature'):
        ids.update(mark.args)
    return ids


def pytest_collection_modifyitems(session, config, items):
    known = registry.feature_ids()
    errors, seen_case_ids = [], {}
    for item in items:
        fids = _item_features(item)
        if not fids:
            errors.append(f'{item.nodeid}: @pytest.mark.feature(...) 없음')
        unknown = fids - known
        if unknown:
            errors.append(f'{item.nodeid}: features.json 에 없는 기능 ID {sorted(unknown)}')
        case = getattr(item, 'callspec', None) and item.callspec.params.get('case')
        if isinstance(case, Case):
            if case.feature_id not in fids:
                errors.append(f'{item.nodeid}: 케이스 id {case.id} 가 테스트의 기능 {sorted(fids)} 로 시작하지 않음')
            other = seen_case_ids.setdefault(case.id, item.nodeid)
            if other != item.nodeid:
                errors.append(f'{item.nodeid}: 케이스 id {case.id} 중복 ({other})')
        if 'harness' not in item.path.parts:
            item.add_marker(pytest.mark.django_db)
    if errors:
        raise pytest.UsageError('테스트 공통 기준 위반:\n  ' + '\n  '.join(errors))

    wanted = {f.strip() for f in config.getoption('--feature').split(',') if f.strip()}
    if wanted:
        wanted.add('HARNESS-01')
        also = {str(p).replace('\\', '/') for p in config.getoption('--also')}
        keep, drop = [], []
        for item in items:
            rel = item.path.relative_to(registry.REPO_ROOT).as_posix()
            (keep if _item_features(item) & wanted or rel in also else drop).append(item)
        if drop:
            config.hook.pytest_deselected(items=drop)
            items[:] = keep


@pytest.fixture(scope='session')
def django_db_setup(django_db_setup, django_db_blocker):
    """Given(공통): 데모 사이트 데이터가 들어 있는 DB."""
    with django_db_blocker.unblock():
        call_command('load_initial_data')
    yield
    shutil.rmtree(settings.MEDIA_ROOT, ignore_errors=True)


@pytest.fixture
def at_time():
    """시각 고정: with at_time('2024-01-01 10:00'): ... (요일·시각에 따라 달라지는 화면용)"""
    from freezegun import freeze_time
    return freeze_time
