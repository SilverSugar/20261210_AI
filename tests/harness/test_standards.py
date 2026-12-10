"""하네스 검증 — 테스트 공통 기준과 기능-소스-테스트 매핑이 지켜지는지 본다(DB 불필요, 선별 실행 때도 늘 돈다)."""
import ast
import importlib.util
import re
import subprocess

import pytest

from tests.support import registry
from tests.support.cases import Case, cases
from tests.support.snapshot import compare

pytestmark = pytest.mark.feature('HARNESS-01')

ROOT = registry.REPO_ROOT
FUNCTIONAL_DIRS = ('functional', 'api', 'data')


def _load_impact():
    spec = importlib.util.spec_from_file_location('impact', ROOT / 'tools' / 'impact.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


impact = _load_impact()


def _repo_files():
    out = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT,
                         capture_output=True, text=True, encoding='utf-8', check=True)
    return [line for line in out.stdout.splitlines() if line]


def _functional_test_files():
    return [p for p in registry.test_files() if p.parent.name in FUNCTIONAL_DIRS]


# ------------------------------------------------------------------ 기능 레지스트리

def test_registry_entries_are_well_formed():
    files = _repo_files()
    problems = []
    for fid, f in registry.features().items():
        if not registry.FEATURE_ID_RE.match(fid):
            problems.append(f'{fid}: ID 형식은 <영문 대문자>-<두 자리 숫자>')
        if not f.get('name') or not f.get('sources'):
            problems.append(f'{fid}: name·sources 필수')
        for pattern in f.get('sources', []):
            if not any(registry.matches(path, [pattern]) for path in files):
                problems.append(f'{fid}: 소스 패턴 {pattern} 에 맞는 파일이 없다(파일 이동·삭제 후 갱신 안 됨)')
        for dep in f.get('depends_on', []):
            if dep not in registry.feature_ids():
                problems.append(f'{fid}: depends_on 의 {dep} 가 없다')
    assert not problems, '\n'.join(problems)


def test_every_repo_file_is_classified():
    # 새 파일을 만들면 features.json 에 기능 소스나 global·ignore·inert 로 등록해야 한다(아니면 선별 실행이 전체로 떨어진다)
    graph = impact.build_graph()
    unmapped = [path for path in _repo_files()
                if any('매핑되지 않음' in why for _, why in impact.analyze([path], graph)['reasons'])]
    assert not unmapped, f'features.json 에 매핑되지 않은 파일: {unmapped}'


def test_every_feature_has_tests():
    missing = [fid for fid, tests in registry.test_map().items() if not tests]
    assert not missing, f'테스트가 없는 기능: {missing}'


# ------------------------------------------------------------------ 테스트 공통 기준(정적 검사)

FORBIDDEN_CALLS = {
    'parametrize': 'Parameterized Testing 은 tests.support.cases 의 cases()/Case 로 한다',
    'call_command': '데이터 적재는 conftest 의 공통 Fixture 를 쓴다',
    'sleep': '시간은 at_time Fixture 로 고정한다',
    'freeze_time': '시간은 at_time Fixture 로 고정한다',
    'BeautifulSoup': 'HTML 해석은 tests.support.web.Screen 을 쓴다',
    'Paginator': '내부 구현 대신 화면 결과를 검증한다',
}
FORBIDDEN_IMPORTS = {
    'bakerydemo': '기능 테스트는 내부 구현을 import 하지 않는다(필요하면 tests/support 에 둔다)',
    'requests': '외부 네트워크 호출 금지',
    'urllib.request': '외부 네트워크 호출 금지',
    'factory': 'Factory 는 tests/support/factories.py 에만 둔다',
    'unittest': 'pytest 스타일로 쓴다',
}
SUPPORT_NAMES = {'visit', 'submit', 'assert_ok', 'assert_shows', 'assert_redirects', 'assert_links_to', 'squash',
                 'compare', 'logical_snapshot', 'demo_page', 'stream'}


def _violations(path):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    source = path.read_text(encoding='utf-8').splitlines()
    rel = path.relative_to(ROOT).as_posix()
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or '']
            for name in names:
                for banned, why in FORBIDDEN_IMPORTS.items():
                    if name == banned or name.startswith(banned + '.'):
                        found.append(f'{rel}:{node.lineno} import {name} — {why}')
        elif isinstance(node, ast.Call):
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, 'id', '')
            if name in FORBIDDEN_CALLS:
                found.append(f'{rel}:{node.lineno} {name}() — {FORBIDDEN_CALLS[name]}')
        elif isinstance(node, ast.ClassDef):
            found.append(f'{rel}:{node.lineno} class {node.name} — 테스트는 함수로, 공통 코드는 tests/support 에')
        elif isinstance(node, ast.FunctionDef):
            if node.name in SUPPORT_NAMES:
                found.append(f'{rel}:{node.lineno} def {node.name} — tests/support 의 같은 이름 도우미와 중복')
            if node.name.startswith('test_'):
                body = '\n'.join(source[node.lineno - 1:node.end_lineno])
                for step in ('# Given', '# When', '# Then'):
                    if step not in body:
                        found.append(f'{rel}:{node.lineno} {node.name} — Given–When–Then 중 {step!r} 없음')
                marks = [d for d in node.decorator_list if 'feature' in ast.unparse(d)]
                module_mark = 'pytestmark' in path.read_text(encoding='utf-8')
                if not marks and not module_mark:
                    found.append(f'{rel}:{node.lineno} {node.name} — @pytest.mark.feature 없음')
    return found


@cases(
    Case('HARNESS-01-normal-functional-tests-follow-standard', 'normal', given={'dirs': FUNCTIONAL_DIRS}),
)
def test_functional_tests_follow_common_standard(case):
    # Given: 기능·API·데이터 테스트 파일
    files = [p for p in registry.test_files() if p.parent.name in case.given['dirs']]
    # When: 공통 기준을 정적으로 검사한다
    problems = [v for p in files for v in _violations(p)]
    # Then: 위반이 없다
    assert files
    assert not problems, '테스트 공통 기준 위반:\n' + '\n'.join(problems)


def test_case_ids_are_unique_across_suite():
    ids = []
    for path in _functional_test_files() + [ROOT / 'tests' / 'harness' / 'test_standards.py']:
        ids += re.findall(r"Case\(\s*'([^']+)'", path.read_text(encoding='utf-8'))
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    assert not dupes, f'케이스 id 중복: {dupes}'


@cases(
    Case('HARNESS-01-error-unknown-kind', 'error', given={'id': 'X-01-odd-a', 'kind': 'odd'}),
    Case('HARNESS-01-error-id-without-kind', 'error', given={'id': 'X-01-a', 'kind': 'normal'}),
)
def test_case_rejects_malformed_definition(case):
    # Given/When: 잘못된 Case 정의 / Then: 즉시 거부
    with pytest.raises(ValueError):
        Case(case.given['id'], case.given['kind'])


# ------------------------------------------------------------------ 스냅샷 비교 규칙

@cases(
    Case('HARNESS-01-normal-same', 'normal', given={'a': {'x': 1}, 'b': {'x': 1}}, expect={'diffs': 0, 'added': 0}),
    Case('HARNESS-01-normal-new-key-allowed', 'normal', given={'a': {'x': 1}, 'b': {'x': 1, 'y': 2}},
         expect={'diffs': 0, 'added': 1}),
    Case('HARNESS-01-error-key-removed', 'error', given={'a': {'x': 1, 'y': 2}, 'b': {'x': 1}}, expect={'diffs': 1, 'added': 0}),
    Case('HARNESS-01-error-value-changed', 'error', given={'a': {'x': [1, 2]}, 'b': {'x': [1, 3]}}, expect={'diffs': 1, 'added': 0}),
    Case('HARNESS-01-error-list-shorter', 'error', given={'a': [1, 2], 'b': [1]}, expect={'diffs': 1, 'added': 0}),
    Case('HARNESS-01-normal-json-text-to-json-column', 'normal', given={'a': {'f': '{"x": 1}'}, 'b': {'f': {'x': 1}}},
         expect={'diffs': 0, 'added': 0}),
    Case('HARNESS-01-error-json-text-content-changed', 'error', given={'a': {'f': '{"x": 1}'}, 'b': {'f': {'x': 2}}},
         expect={'diffs': 1, 'added': 0}),
)
def test_snapshot_compare_rules(case):
    # Given: 기준점 a, 새 결과 b / When: 비교 / Then: 규칙대로 불일치·추가를 센다
    diffs, added = compare(case.given['a'], case.given['b'])
    assert (len(diffs), len(added)) == (case.expect['diffs'], case.expect['added'])


# ------------------------------------------------------------------ 영향 분석(Git Diff → 기능 → 테스트)

@cases(
    Case('HARNESS-01-normal-model-change', 'normal', given={'files': ['bakerydemo/blog/models.py']},
         expect={'full': False, 'includes': {'BLOG-01', 'BLOG-02', 'BLOG-03', 'API-04', 'DATA-01'},
                 'excludes': {'LOC-03', 'FORM-02'}}),
    Case('HARNESS-01-normal-page-template', 'normal',
         given={'files': ['bakerydemo/templates/locations/location_page.html']},
         expect={'full': False, 'includes': {'LOC-02', 'LOC-03', 'LOC-04'}, 'excludes': {'BLOG-01', 'SEARCH-01'}}),
    Case('HARNESS-01-normal-search-view-with-dependent-feature', 'normal', given={'files': ['bakerydemo/search/views.py']},
         expect={'full': False, 'includes': {'SEARCH-01', 'SEARCH-02', 'SEARCH-03', 'LAYOUT-06'}, 'excludes': {'LOC-03'}}),
    Case('HARNESS-01-boundary-indirect-via-import', 'boundary', given={'files': ['bakerydemo/base/blocks.py']},
         expect={'full': False, 'includes': {'STREAM-01', 'BLOG-02', 'BREAD-02', 'LOC-02', 'HOME-01'}, 'excludes': set()}),
    Case('HARNESS-01-boundary-indirect-via-template-tag', 'boundary',
         given={'files': ['bakerydemo/templates/base/include/footer_text.html']},
         expect={'full': False, 'includes': {'LAYOUT-03', 'HOME-01', 'BLOG-01', 'SEARCH-01'}, 'excludes': set()}),
    Case('HARNESS-01-boundary-test-file-only', 'boundary', given={'files': ['tests/functional/test_blog.py']},
         expect={'full': False, 'includes': set(), 'excludes': {'BLOG-01'}, 'test_files': {'tests/functional/test_blog.py'}}),
    Case('HARNESS-01-boundary-docs-only', 'boundary', given={'files': ['readme.md', 'agents.md']},
         expect={'full': False, 'includes': set(), 'excludes': set(), 'nothing': True}),
    Case('HARNESS-01-boundary-inert-template', 'boundary', given={'files': ['bakerydemo/templates/search/search_box.html']},
         expect={'full': False, 'includes': set(), 'excludes': set(), 'nothing': True}),
    Case('HARNESS-01-error-settings-change-runs-all', 'error', given={'files': ['bakerydemo/settings/base.py']},
         expect={'full': True}),
    Case('HARNESS-01-error-requirements-change-runs-all', 'error', given={'files': ['requirements/base.txt']},
         expect={'full': True}),
    Case('HARNESS-01-error-unmapped-file-runs-all', 'error', given={'files': ['bakerydemo/brand_new_module.py']},
         expect={'full': True}),
)
def test_impact_selects_related_tests_from_changed_files(case):
    # Given: 바뀐 파일 목록
    # When: 영향 분석을 한다
    result = impact.analyze(case.given['files'])
    args = impact.pytest_args(result)
    # Then: 관련 기능만 고르거나, 불명확하면 전체, 영향 없으면 실행 안 함
    assert result['full'] is case.expect['full']
    if case.expect['full']:
        assert args == []
        return
    assert case.expect['includes'] <= result['features'], sorted(result['features'])
    assert not (case.expect['excludes'] & result['features']), sorted(result['features'])
    assert result['test_files'] == case.expect.get('test_files', set())
    if case.expect.get('nothing'):
        assert args is None
    else:
        assert any(a.startswith('--feature=') and 'HARNESS-01' in a for a in args)
