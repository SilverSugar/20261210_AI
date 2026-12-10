"""Parameterized Testing 공통 구조.

같은 실행·검증 흐름을 쓰는 케이스는 Case 로 적고 cases(...) 로 펼친다.
    @cases(
        Case('BREAD-01-normal-first-page', 'normal', given={'page': '1'}, expect={'count': 12}),
        Case('BREAD-01-error-not-a-number', 'error', given={'page': 'abc'}, expect={'count': 12}),
    )
    def test_x(client, case): ...

- id     : <기능 ID>-<kind>-<설명>. 스위트 전체에서 유일하다(conftest 가 수집 때 검사).
- kind   : normal(정상값) | boundary(경계값) | error(예외값)
- given  : 입력(When 에 넘길 값과 Given 상태를 고르는 값)
- expect : 기대 결과(Then 에서 볼 값)
"""
from dataclasses import dataclass, field

import pytest

from .registry import CASE_KINDS


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    given: dict = field(default_factory=dict)
    expect: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.kind not in CASE_KINDS:
            raise ValueError(f'{self.id}: kind 는 {CASE_KINDS} 중 하나여야 한다 (받은 값: {self.kind!r})')
        if f'-{self.kind}-' not in self.id:
            raise ValueError(f'{self.id}: id 는 <기능 ID>-{self.kind}-<설명> 형식이어야 한다')

    @property
    def feature_id(self):
        return self.id.split(f'-{self.kind}-', 1)[0]


def _slug(value):
    import re
    return re.sub(r'[^a-z0-9]+', '-', str(value).lower()).strip('-') or 'root'


def expand(feature_id, kind, key, values, expect=None):
    """같은 기대값을 여러 입력에 적용할 때: expand('LAYOUT-04', 'normal', 'url', ['/', '/blog/'])"""
    return [Case(f'{feature_id}-{kind}-{_slug(v)}', kind, given={key: v}, expect=dict(expect or {})) for v in values]


def cases(*items, argname='case'):
    items = [c for item in items for c in (item if isinstance(item, (list, tuple)) else [item])]
    ids = [c.id for c in items]
    if len(set(ids)) != len(ids):
        raise ValueError(f'케이스 id 중복: {ids}')
    return pytest.mark.parametrize(argname, [pytest.param(c, id=c.id) for c in items])
