"""변경 영향 분석 → 관련 테스트만 골라 실행한다.

    python tools/impact.py                      # origin/main 대비 + 작업 트리 변경을 분석해 보고
    python tools/impact.py --run                # 골라낸 테스트를 실행
    python tools/impact.py --base HEAD~1 --run  # 기준 커밋 지정
    python tools/impact.py --files a.py b.html  # 변경 파일을 직접 준다(도구 자체 검증용)
    python tools/impact.py --full --run         # 전체 회귀(병합 전 필수)
    python tools/impact.py map [--json]         # 기능 ↔ 소스 ↔ 테스트 매핑 조회

규칙(tests/features.json)
1. ignore  패턴(문서·배포 설정)              → 테스트를 고르지 않는다
2. 테스트 파일(tests/**/test_*.py)             → 그 파일을 실행
3. global 패턴(설정·의존성·마이그레이션·공통 하네스) → 전체 실행
4. 그 밖의 파일 → 의존 그래프로 '이 파일에 기대는 파일'을 전이적으로 모으고(직·간접 의존),
   그 파일들을 소스로 가진 기능 + 그 기능에 depends_on 하는 기능의 테스트를 실행
5. inert 패턴(참조되지 않는 파일)            → 테스트를 고르지 않는다
6. 어느 기능에도 닿지 않는 파일               → 영향 범위를 확정할 수 없다 → 전체 실행
하네스(HARNESS-01)는 선별 실행 때도 늘 함께 돈다.

의존 그래프(정적 분석)
- Python import: bakerydemo/ 아래 모듈 사이의 import / from-import(상대 import 포함)
- 템플릿: {% extends %} · {% include %} → 대상 템플릿, {% load x %} → templatetags/x.py
- Python 안의 템플릿 이름 문자열('blog/blog_index_page.html', inclusion_tag 등) → 그 템플릿
"""
import argparse
import ast
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from tests.support import registry  # noqa: E402

APP = 'bakerydemo'
TEMPLATE_DIR = f'{APP}/templates/'
_TPL_REF_RE = re.compile(r'{%\s*(?:extends|include)\s+["\']([^"\']+)["\']')
_TPL_LOAD_RE = re.compile(r'{%\s*load\s+([^%]+)%}')
_PY_TPL_RE = re.compile(r'["\']([\w./-]+\.html)["\']')


# ------------------------------------------------------------------ 의존 그래프

def _app_files(suffix):
    return sorted(p.relative_to(REPO_ROOT).as_posix() for p in (REPO_ROOT / APP).rglob(f'*{suffix}'))


def _module_to_file(module, existing):
    base = module.replace('.', '/')
    for cand in (f'{base}.py', f'{base}/__init__.py'):
        if cand in existing:
            return cand
    return None


def _py_imports(path, existing):
    tree = ast.parse((REPO_ROOT / path).read_text(encoding='utf-8'))
    package = path.rsplit('/', 1)[0].replace('/', '.')
    targets = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split('.')
                base = '.'.join(parts[:len(parts) - node.level + 1])
                mod = f'{base}.{node.module}' if node.module else base
            else:
                mod = node.module or ''
            names = [mod] + [f'{mod}.{a.name}' for a in node.names]
        else:
            continue
        for name in names:
            f = _module_to_file(name, existing)
            if f and f != path:
                targets.add(f)
    return targets


def build_graph():
    """파일 → 그 파일이 기대는(사용하는) 파일들."""
    py_files = _app_files('.py')
    existing = set(py_files)
    templates = _app_files('.html')
    tags = {p.rsplit('/', 1)[1][:-3]: p for p in py_files if '/templatetags/' in p}
    uses = defaultdict(set)
    for path in py_files:
        uses[path] |= _py_imports(path, existing)
        for name in _PY_TPL_RE.findall((REPO_ROOT / path).read_text(encoding='utf-8')):
            if f'{TEMPLATE_DIR}{name}' in templates:
                uses[path].add(f'{TEMPLATE_DIR}{name}')
    for path in templates:
        text = (REPO_ROOT / path).read_text(encoding='utf-8')
        for name in _TPL_REF_RE.findall(text):
            if f'{TEMPLATE_DIR}{name}' in templates:
                uses[path].add(f'{TEMPLATE_DIR}{name}')
        for libs in _TPL_LOAD_RE.findall(text):
            for lib in libs.split():
                if lib in tags:
                    uses[path].add(tags[lib])
    return uses


def dependents(changed, graph):
    """changed 에 직·간접으로 기대는 파일 전부(자기 자신 포함)."""
    reverse = defaultdict(set)
    for src, targets in graph.items():
        for t in targets:
            reverse[t].add(src)
    seen, stack = set(changed), list(changed)
    while stack:
        for parent in reverse[stack.pop()]:
            if parent not in seen:
                seen.add(parent)
                stack.append(parent)
    return seen


# ------------------------------------------------------------------ 변경 파일

def _git(*args):
    out = subprocess.run(['git', *args], cwd=REPO_ROOT, capture_output=True, text=True, encoding='utf-8')
    return out.stdout.splitlines() if out.returncode == 0 else None


def changed_files(base):
    files = set()
    committed = _git('diff', '--name-only', f'{base}...HEAD')
    if committed is None:
        raise SystemExit(f'기준 {base!r} 을(를) 찾을 수 없다. --base 로 커밋을 지정한다.')
    files.update(committed)
    files.update(_git('diff', '--name-only', 'HEAD') or [])
    files.update(_git('ls-files', '--others', '--exclude-standard') or [])
    return sorted(f for f in files if f)


def default_base():
    return 'origin/main' if _git('rev-parse', '--verify', '--quiet', 'origin/main') else 'HEAD'


# ------------------------------------------------------------------ 선별

def analyze(files, graph=None):
    """{'full': bool, 'features': set, 'test_files': set, 'reasons': [(file, 판단)]}"""
    graph = graph if graph is not None else build_graph()
    result = {'full': False, 'features': set(), 'test_files': set(), 'reasons': []}
    for path in files:
        if registry.matches(path, registry.rule_patterns('ignore')):
            result['reasons'].append((path, 'ignore — 테스트 영향 없음'))
        elif path.startswith('tests/') and re.search(r'/test_[^/]+\.py$', path):
            result['test_files'].add(path)
            result['reasons'].append((path, '테스트 파일 — 그 파일 실행'))
        elif registry.matches(path, registry.rule_patterns('global')):
            result['full'] = True
            result['reasons'].append((path, 'global — 전체 실행'))
        elif registry.matches(path, registry.rule_patterns('inert')):
            result['reasons'].append((path, 'inert — 참조되지 않는 파일'))
        else:
            affected = dependents({path}, graph)
            fids = set()
            for f in affected:
                fids |= registry.features_for_source(f)
            if fids:
                fids = registry.dependents_closure(fids)
                result['features'] |= fids
                via = sorted(affected - {path})
                note = f' (간접: {", ".join(via[:5])}{" …" if len(via) > 5 else ""})' if via else ''
                result['reasons'].append((path, f'기능 {", ".join(sorted(fids))}{note}'))
            else:
                result['full'] = True
                result['reasons'].append((path, '어느 기능에도 매핑되지 않음 — 영향 범위 불명 → 전체 실행'))
    return result


def pytest_args(result):
    if result['full']:
        return []
    if not result['features'] and not result['test_files']:
        return None
    args = ['--feature=' + ','.join(sorted(result['features'] | {'HARNESS-01'}))]
    args += [f'--also={f}' for f in sorted(result['test_files'])]
    return args


# ------------------------------------------------------------------ 매핑 조회

def mapping():
    tests = registry.test_map()
    return {fid: {'name': f['name'], 'sources': f['sources'], 'depends_on': f.get('depends_on', []),
                  'tests': tests.get(fid, [])}
            for fid, f in registry.features().items()}


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', nargs='?', default='select', choices=['select', 'map'])
    parser.add_argument('--base', help='비교 기준 커밋(기본: origin/main, 없으면 HEAD)')
    parser.add_argument('--files', nargs='*', help='변경 파일을 직접 지정')
    parser.add_argument('--full', action='store_true', help='전체 회귀')
    parser.add_argument('--run', action='store_true', help='골라낸 테스트를 실행')
    parser.add_argument('--json', action='store_true', help='JSON 으로 출력')
    argv = list(sys.argv[1:] if argv is None else argv)
    extra = argv[argv.index('--') + 1:] if '--' in argv else []  # -- 뒤는 pytest 로 넘긴다
    argv = argv[:argv.index('--')] if '--' in argv else argv
    opts = parser.parse_args(argv)

    if opts.command == 'map':
        data = mapping()
        if opts.json:
            print(json.dumps(data, ensure_ascii=False, indent=1))
        else:
            for fid, f in data.items():
                print(f'{fid}  {f["name"]}')
                print(f'  sources: {", ".join(f["sources"])}')
                print(f'  tests  : {", ".join(f["tests"]) or "(없음)"}')
        return 0

    if opts.full:
        result = {'full': True, 'features': set(), 'test_files': set(), 'reasons': [('-', '--full 지정')]}
    else:
        files = opts.files if opts.files is not None else changed_files(opts.base or default_base())
        result = analyze(files)
    args = pytest_args(result)

    if opts.json:
        print(json.dumps({'full': result['full'], 'features': sorted(result['features']),
                          'test_files': sorted(result['test_files']), 'pytest_args': args,
                          'reasons': result['reasons']}, ensure_ascii=False, indent=1))
    else:
        for path, why in result['reasons']:
            print(f'  {path}: {why}')
        if args is None:
            print('=> 실행할 테스트 없음')
        elif not args:
            print('=> 전체 회귀 실행')
        else:
            print(f'=> 선별 실행: pytest {" ".join(args)}')

    if opts.run and args is not None:
        return subprocess.call([sys.executable, '-m', 'pytest', *args, *extra], cwd=REPO_ROOT)
    return 0


if __name__ == '__main__':
    sys.exit(main())
