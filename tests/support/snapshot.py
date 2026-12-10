"""스냅샷 저장·비교 — 기준점(레거시)에서 저장한 결과와 업그레이드 후 결과를 같은 규칙으로 견준다.

비교 규칙(agents.md 2.12):
- dict: 기준점에 있던 키는 반드시 있고 값이 같아야 한다. 새로 생긴 키는 허용한다(added 로 보고).
- list: 길이와 순서가 같아야 하고, 원소끼리 같은 규칙으로 비교한다.
- 그 밖의 값: 같아야 한다.
- 기준점이 JSON 텍스트이고 새 값이 JSON 값(dict·list)이면 텍스트를 풀어 내용으로 비교한다(컬럼 형식만 바뀐 경우).
저장: pytest --snapshot-update (기준점을 다시 뜰 때만. 업그레이드 단계에서는 쓰지 않는다)
"""
import json
from pathlib import Path

SNAPSHOT_DIR = Path(__file__).resolve().parents[1] / 'snapshots'
UPDATE = False  # conftest 가 --snapshot-update 로 켠다


def compare(expected, actual, path='$'):
    """(diffs, added) 를 돌려준다. diffs 가 비어 있으면 일치."""
    diffs, added = [], []
    if isinstance(expected, str) and isinstance(actual, (dict, list)):
        # 저장 형식만 바뀐 경우(JSON 을 담은 텍스트 컬럼 → JSON 컬럼, 예: Wagtail 3.0 FormSubmission.form_data)는 내용으로 비교한다
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key, value in expected.items():
            if key not in actual:
                diffs.append(f'{path}.{key}: 사라짐 (기준점: {value!r:.120})')
            else:
                d, a = compare(value, actual[key], f'{path}.{key}')
                diffs += d
                added += a
        added += [f'{path}.{key}' for key in actual if key not in expected]
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            diffs.append(f'{path}: 길이 {len(expected)} → {len(actual)}')
        for i, (e, a) in enumerate(zip(expected, actual)):
            d, ad = compare(e, a, f'{path}[{i}]')
            diffs += d
            added += ad
    elif expected != actual:
        diffs.append(f'{path}: {expected!r:.120} → {actual!r:.120}')
    return diffs, added


def load(name):
    path = SNAPSHOT_DIR / f'{name}.json'
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding='utf-8'))


def save(name, data):
    path = SNAPSHOT_DIR / f'{name}.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')


def assert_matches(name, actual):
    """Then 단계 공통 검증: 기준점 스냅샷과 같은가."""
    actual = json.loads(json.dumps(actual, ensure_ascii=False, default=str))
    if UPDATE:
        save(name, actual)
        return
    expected = load(name)
    assert expected is not None, f'스냅샷 없음: tests/snapshots/{name}.json (기준점에서 pytest --snapshot-update 로 만든다)'
    diffs, _added = compare(expected, actual)
    assert not diffs, f'스냅샷 {name} 불일치 {len(diffs)}건:\n' + '\n'.join(diffs[:40])
