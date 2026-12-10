# 회귀 테스트 표준

업그레이드(Wagtail 2.16 · Django 4.0 · Python 3.10 → Wagtail 8.1 · Django 6 · Python 3.12) 동안 **유저 화면과 외부 연동 API가 그대로인지** 지키는 테스트다.
같은 테스트가 레거시와 목표 환경에서 **수정 없이** 통과해야 한다.

## 실행

```powershell
# 설치(한 번): 테스트 의존성
python ..\setup\kituv.py pip install -p .venv -r requirements\test.txt

.\.venv\Scripts\python.exe -m pytest                         # 전체 회귀(약 30초)
.\.venv\Scripts\python.exe tools\impact.py                   # 변경 영향 분석(무엇이 돌지 보고만)
.\.venv\Scripts\python.exe tools\impact.py --run             # 영향받는 테스트만 실행
.\.venv\Scripts\python.exe tools\impact.py --full --run      # 병합 전 전체 회귀(필수)
.\.venv\Scripts\python.exe tools\impact.py map               # 기능 ↔ 소스 ↔ 테스트 조회(--json 가능)
.\.venv\Scripts\python.exe -m pytest --feature=BLOG-01,BLOG-03   # 기능 ID 로 골라 실행
```

## 구조

| 경로 | 역할 |
|---|---|
| `features.json` | 기능 ID 레지스트리와 기능→소스 매핑, 전체 실행(global)·무시(ignore)·미참조(inert) 규칙 |
| `conftest.py` | 공통 Fixture(데모 DB, 시간 고정)와 수집 규칙(기능 마커·케이스 ID 강제, `--feature` 선별) |
| `support/cases.py` | Parameterized Testing 의 `Case`·`cases()`·`expand()` |
| `support/factories.py` | 도메인별 Factory(이미지, 문서, 원산지·종류·재료, 사람, 빵·블로그·지점 페이지) |
| `support/web.py` | 화면 검증(`visit`·`submit`·`Screen`·`assert_*`·렌디션 URL 규칙) |
| `support/observe.py` | 화면 밖 관측값(폼 제출, 검색어 hit, 미디어 파일). 버전별 모델 위치 차이를 여기서만 흡수 |
| `support/snapshot.py` | 기준점 스냅샷 저장·비교(새 키 허용, 기존 값 변경·삭제 불허) |
| `support/dbsnapshot.py` | DB 논리 스냅샷(저장 형식 차이를 지운 사용자 데이터) |
| `support/embeds.py` | oEmbed 로컬 stub(외부 네트워크 없음) |
| `functional/` | 유저 화면 기능 테스트 |
| `api/` | `/api/v2/`, `/sitemap.xml` 스냅샷 테스트 |
| `data/` | DB 데이터 보존 테스트 |
| `harness/` | 하네스 검증(아래 규칙 위반을 잡는다, DB 없이 1초) |
| `snapshots/` | 기준점(레거시)에서 뜬 스냅샷. 업그레이드 중에는 다시 뜨지 않는다 |
| `../tools/impact.py` | Git Diff → 영향 기능 → 테스트 선별 |
| `../tools/db_snapshot.py` | 실제 DB(작업본)의 업그레이드 전후 비교 |

## 1. 기능 ID

- 형식 `<영역>-<두 자리>`: `LAYOUT` `HOME` `PAGE` `STREAM` `BLOG` `BREAD` `LOC` `GALLERY` `FORM` `SEARCH` `MEDIA` `API` `DATA` `HARNESS`.
- 목록과 소스 매핑은 `features.json` 하나에만 둔다. 기능→테스트 매핑은 각 테스트의 `@pytest.mark.feature("ID")`가 원본이다(`impact.py map`이 모아 보여 준다).
- 기능 하나에 테스트 여러 개, 테스트 하나에 기능 여러 개(다대다)가 가능하다.
- `depends_on`: A가 B의 동작에 기댄다(예: `LAYOUT-06 → SEARCH-01`). B가 바뀌면 A의 테스트도 돈다.

## 2. 테스트 작성 규칙

- **Given–When–Then**: 테스트 함수 본문에 `# Given`, `# When`, `# Then` 주석으로 단계를 나눈다.
- **관측 가능한 동작만**: HTTP 상태, 리다이렉트, 화면의 글자·링크·이미지, API 응답, 저장된 데이터, 보낸 메일을 본다. 기능 테스트는 `bakerydemo` 내부를 import 하지 않는다(필요하면 `support/`에 둔다).
- **레거시 특성은 그대로 고정한다**: 이상해 보여도 지금의 동작이 기준이다(예: 화요일은 늘 '닫힘'). 이런 케이스에는 이유를 주석으로 달고 `agents.md` 3.5에 기록한다.
- 기대값은 기준점에서 실제 화면으로 확인한 값만 쓴다.

## 3. Fixture

| Fixture | 범위 | 하는 일 |
|---|---|---|
| `django_db_setup` | 세션 | 빈 테스트 DB에 마이그레이션 후 운영 명령 `load_initial_data`로 데모 데이터를 넣는다. 끝나면 임시 미디어 폴더를 지운다 |
| (자동) `django_db` | 테스트 | `harness/` 밖의 모든 테스트에 붙는다. 트랜잭션 롤백으로 테스트 사이 데이터가 남지 않는다 |
| `client` | 테스트 | 브라우저 역할(pytest-django). CSRF 검사가 필요하면 `Client(enforce_csrf_checks=True)` |
| `mailoutbox` | 테스트 | 보낸 메일(메모리 백엔드) |
| `at_time` | 테스트 | `with at_time('2024-01-01 10:00'):` — '지금'을 고정 |

- 테스트 설정은 `bakerydemo/settings/test.py`(임시 미디어, 메모리 메일, oEmbed stub, 빠른 해시).
- 파일 저장소는 같은 이름이 있으면 접미사를 붙인다. 파일명·문서 id에 기대는 검증은 Factory가 돌려준 객체의 값(`doc.filename`)으로 하거나 자리표시로 정규화한다.

## 4. Factory

- 기본값만으로 화면에 뜰 수 있는 유효한 데이터를 만든다. 테스트는 검증에 필요한 속성만 바꾼다(`BreadPageFactory(title='Seed Loaf', ingredients=['Rye flour'])`).
- 의존 관계는 Factory가 만든다: 빵 → 원산지·종류·이미지, 블로그 글 → 이미지(+ `authors=`·`tags=`), 지점 → 이미지(+ `hours=`).
- 참조 데이터(원산지·종류·재료)는 이름으로 `get_or_create` 해 중복을 막는다.
- 페이지는 데모 트리의 알맞은 부모 아래에 만든다(`parent=`로 바꿀 수 있다). `first_published_at`은 '지금'이라 `at_time`으로 순서를 정할 수 있다.
- 본문은 `stream(('heading_block', {...}), ...)`로 만든다.
- 새 도메인 데이터가 필요하면 **먼저 기존 Factory를 재정의해 쓸 수 있는지** 보고, 안 되면 `support/factories.py`에 추가한다(테스트 파일 안에 Factory를 만들지 않는다).

## 5. Parameterized Testing

- 실행·검증 흐름이 같고 입력과 기대값만 다르면 `cases(Case(...), ...)`로 펼친다. `pytest.mark.parametrize`를 직접 쓰지 않는다.
- `Case(id, kind, given={...}, expect={...})`
  - `id`: `<기능 ID>-<kind>-<설명>`, 스위트 전체에서 유일(수집 때 검사)
  - `kind`: `normal`(정상값) · `boundary`(경계값) · `error`(예외값)
- 같은 기대값을 여러 입력에 적용할 때는 `expand('LAYOUT-04', 'normal', 'url', [...])`를 쓴다.
- 케이스 추가 = `Case` 한 줄 추가. 흐름이 달라지면 테스트 함수를 나눈다.

## 6. 스냅샷(API·사이트맵·DB)

- 기준점(레거시)에서만 `pytest --snapshot-update`로 뜬다. **업그레이드 중에는 다시 뜨지 않는다.**
- 비교 규칙: 기준점에 있던 키는 있어야 하고 값이 같아야 한다. 새 키는 허용한다. 리스트는 길이와 순서가 같아야 한다.
- 실제 DB: `tools/db_snapshot.py dump`로 업그레이드 전후를 떠서 `compare` 한다. 기준점은 `snapshots/db/workdb-legacy.json`이다.

## 7. 선별 실행과 전체 회귀

`tools/impact.py`가 Git Diff로 바뀐 파일을 모으고 아래 순서로 판단한다.

1. `ignore`(문서·배포 설정) → 고르지 않음
2. 테스트 파일 → 그 파일
3. `global`(설정, 의존성, 마이그레이션, fixture, 공통 하네스, 스냅샷) → **전체**
4. `inert`(어디서도 참조하지 않는 파일) → 고르지 않음
5. 그 밖 → 정적 의존 그래프(Python import, 템플릿 extends·include·load, Python 안의 템플릿 이름)로 **직·간접 의존 파일**을 모으고, 그 파일을 소스로 가진 기능 + `depends_on` 기능의 테스트를 실행
6. 어느 기능에도 닿지 않음 → 영향 범위 불명 → **전체**

하네스(HARNESS-01)는 선별 실행 때도 늘 돈다. **병합 전에는 `impact.py --full --run`으로 전체 회귀를 돌린다.**

## 8. 하네스가 검사하는 것(`harness/test_standards.py`)

- `features.json` 형식, 모든 소스 패턴이 실제 파일에 맞는지(파일 이동 후 갱신 누락)
- 레포의 모든 파일이 기능·global·ignore·inert 중 하나로 분류되는지(새 파일 등록 누락)
- 모든 기능에 테스트가 있는지
- 모든 테스트에 기능 마커가 있는지, 케이스 ID가 유일하고 기능 ID로 시작하는지(수집 단계)
- 기능 테스트의 공통 기준: Given–When–Then, 직접 `parametrize` 금지, 테스트 파일 안의 클래스·Factory 금지, 내부 import·네트워크 금지, 직접 데이터 적재·`sleep`·`BeautifulSoup`·`Paginator` 금지, `support/`와 같은 이름의 도우미 재구현 금지
- 스냅샷 비교 규칙, 영향 분석 규칙(케이스별 기대 선별 결과)

## 9. 리뷰 체크리스트

- [ ] 기존 Fixture·Factory·`support/web.py` 검증 함수로 해결되는가? 새 도우미가 필요하면 `support/`에 두었는가?
- [ ] 새 소스 파일을 `features.json`에 등록했는가?(하네스가 잡는다)
- [ ] 같은 흐름의 테스트를 함수로 복제하지 않고 `Case`를 추가했는가?
- [ ] 정상·경계·예외 케이스가 모두 있는가?
- [ ] 기대값이 기준점 화면에서 확인한 값인가? 레거시 특성이면 주석과 `agents.md` 기록이 있는가?
- [ ] 스냅샷을 업그레이드 중에 다시 뜨지 않았는가?
