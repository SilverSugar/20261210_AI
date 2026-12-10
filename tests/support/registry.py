"""기능 레지스트리(tests/features.json) 읽기 — conftest·하네스·tools/impact.py 가 같이 쓴다."""
import fnmatch
import json
import re
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO_ROOT / 'tests' / 'features.json'
FEATURE_ID_RE = re.compile(r'^[A-Z]+-\d{2}$')
CASE_KINDS = ('normal', 'boundary', 'error')

# 테스트 파일의 @pytest.mark.feature("A-01", "B-02") / pytest.mark.feature(...) 를 정적으로 읽는다.
_MARK_RE = re.compile(r'mark\.feature\(([^)]*)\)')
_ID_IN_MARK_RE = re.compile(r'["\']([A-Z]+-\d{2})["\']')


@lru_cache(maxsize=1)
def load():
    with open(REGISTRY_PATH, encoding='utf-8') as f:
        return json.load(f)


def features():
    return load()['features']


def feature_ids():
    return set(features())


def rule_patterns(rule):
    return load()['rules'][rule]['patterns']


def matches(path, patterns):
    """path 는 레포 루트 기준 POSIX 경로. 패턴의 * 는 / 도 넘는다(fnmatch)."""
    return any(fnmatch.fnmatch(path, p) for p in patterns)


def features_for_source(path):
    return {fid for fid, f in features().items() if matches(path, f['sources'])}


def dependents_closure(fids):
    """depends_on 의 역방향 전이 폐쇄: A가 바뀌면 A에 기대는 기능도 영향을 받는다."""
    result = set(fids)
    changed = True
    while changed:
        changed = False
        for fid, f in features().items():
            if fid not in result and result.intersection(f.get('depends_on', [])):
                result.add(fid)
                changed = True
    return result


def test_files():
    return sorted(p for p in (REPO_ROOT / 'tests').rglob('test_*.py'))


def features_in_test_file(path):
    text = Path(path).read_text(encoding='utf-8')
    ids = set()
    for args in _MARK_RE.findall(text):
        ids.update(_ID_IN_MARK_RE.findall(args))
    return ids


def test_map():
    """기능 ID → 그 기능을 검증하는 테스트 파일(레포 기준 경로) 목록."""
    mapping = {fid: [] for fid in features()}
    for path in test_files():
        rel = path.relative_to(REPO_ROOT).as_posix()
        for fid in features_in_test_file(path):
            mapping.setdefault(fid, []).append(rel)
    return mapping
