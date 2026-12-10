"""실제 DB(작업본 bakerydemodb 등)의 논리 스냅샷을 떠서 업그레이드 전후를 비교한다.

    # 업그레이드 전(레거시 환경)
    python tools/db_snapshot.py dump before.json
    # DB 사본을 마이그레이션한 뒤(목표 환경)
    python tools/db_snapshot.py dump after.json
    python tools/db_snapshot.py compare before.json after.json

설정은 DJANGO_SETTINGS_MODULE(기본 bakerydemo.settings.dev)의 DB 를 쓴다. 읽기만 한다.
비교 규칙은 테스트 스냅샷과 같다(기존 값의 변경·삭제는 불일치, 새 컬럼은 허용). 블록 id 까지 비교한다.
"""
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))


def dump(out):
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bakerydemo.settings.dev')
    import django
    django.setup()
    from tests.support.dbsnapshot import logical_snapshot
    data = json.loads(json.dumps(logical_snapshot(include_block_ids=True), default=str))
    Path(out).write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(f'{out}: ' + ', '.join(f'{k} {len(v)}' for k, v in data.items()))
    return 0


def compare(before, after):
    from tests.support.snapshot import compare as cmp
    a = json.loads(Path(before).read_text(encoding='utf-8'))
    b = json.loads(Path(after).read_text(encoding='utf-8'))
    diffs, added = cmp(a, b)
    if added:
        print(f'새 필드 {len(added)}건(허용): ' + ', '.join(added[:20]) + (' …' if len(added) > 20 else ''))
    if diffs:
        print(f'불일치 {len(diffs)}건:')
        print('\n'.join(diffs[:100]))
        return 1
    print('일치: 기존 데이터가 그대로다')
    return 0


def main(argv):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass
    if len(argv) == 2 and argv[0] == 'dump':
        return dump(argv[1])
    if len(argv) == 3 and argv[0] == 'compare':
        return compare(argv[1], argv[2])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
