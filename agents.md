# agents.md — bakerydemo 현대화 (Wagtail 8.1 · Django 6 · Python 3.12)

이 문서는 이 레포에서 일하는 에이전트와 사람이 따를 작업 기준이다.
목표는 **동작을 바꾸지 않고 기반만 올리는 것**이다. 새 기능, 디자인 개편, 리팩터링은 범위 밖이다.

---

## 1. 현황

- **프로젝트**: The Wagtail Bakery 데모 사이트. 공개 원본 `wagtail/bakerydemo` 64a1021(2022-04-11)을 그대로 가져왔다.
- **기준 커밋**: `e6ce35a` (레거시 원본)
- **원격 저장소**: `origin` = https://github.com/SilverSugar/20261210_AI (private)

| 영역 | 현재 |
|---|---|
| Python | `runtime.txt` 3.10.2, `.venv` 3.10.22 (uv 관리, pip 없음 → `uv pip` 사용) |
| Django | 4.0.10 (`>=4.0,<4.1`) |
| Wagtail | 2.16.3 (`>=2.16,<2.17`), `wagtailfontawesome` 1.1.4 |
| 주변 | Pillow 9.5.0, DRF 3.15.1, django-filter 21.1, taggit 2.1.0, modelcluster 5.3, treebeard 4.7.1, debug-toolbar 3.8.1 |
| 운영 의존성 | elasticsearch 5.5.3, boto3 1.9.189, botocore 1.12, psycopg2 2.x, uwsgi 2.0, whitenoise 5.0, django-storages 1.8, google-cloud-storage 1.20, dj-database-url 0.4.1 |
| DB | 기본 SQLite(`bakerydemodb`, git 제외), 운영은 `DATABASE_URL`(Postgres) |
| 검색 | 기본 `wagtail.search.backends.database`, 운영은 Elasticsearch 선택 |
| 화면 | 서버 렌더링 템플릿, Bootstrap 3.3.7 + jQuery 1.12.4 + html5shiv + respond.js (`static/js`에 직접 포함) |
| 아이콘 | Bootstrap Glyphicons + Font Awesome 4 (`wagtailfontawesome`), 관리자 메뉴는 `fa-*` |
| 다국어 | `WAGTAIL_I18N_ENABLED`, 언어 en/de/ar, `simple_translation` |
| 데모 데이터 | `base/fixtures/bakerydemo.json`(페이지 31, 이미지 37 등)과 `base/fixtures/media/`, 명령은 `load_initial_data` |
| 테스트 | 원본은 0개. 기준점 회귀 테스트 178개를 추가했다(6절, `tests/README.md`) |

### 페이지 트리 (fixture 기준)

```
/ (root)
└─ /home/                HomePage
   ├─ /home/about/       StandardPage
   ├─ /home/blog/        BlogIndexPage (RoutablePage) → BlogPage ×6
   ├─ /home/breads/      BreadsIndexPage → BreadPage ×11
   ├─ /home/locations/   LocationsIndexPage → LocationPage ×6
   ├─ /home/gallery/     GalleryPage
   └─ /home/contact-us/  FormPage (이메일 폼)
```

---

## 2. 반드시 유지할 기능 (회귀 체크리스트)

범위는 사용자가 보는 화면과 외부 연동 API이며, 관리자 편집 기능은 3절에 따로 적었다.
각 항목은 **기준점(업그레이드 전)에서 캡처한 결과와 업그레이드 후 결과를 비교**해 확인한다.

### 2.1 공통 레이아웃 (모든 페이지)
- [ ] 상단 메뉴(`top_menu`, `top_menu_children`): `show_in_menus` 페이지와 드롭다운 하위 메뉴, 현재 페이지 active 표시
- [ ] 브레드크럼(`breadcrumbs`, `fa-home` 아이콘)
- [ ] 푸터: FooterText 스니펫 본문, 소셜 아이콘(`fa-stack`, `fa-twitter`, `fa-github`, `fa-link`)
- [ ] 헤더 검색창(`search_box.html`)에서 `/search/?q=`로 이동
- [ ] 히어로/인덱스 헤더 이미지(`header-hero.html`, `header-index.html`)
- [ ] 웹폰트(Alegreya, Lato, Lora, Open Sans)와 Glyphicons 로딩
- [ ] Bootstrap 반응형 레이아웃(모바일 햄버거 메뉴 토글은 JS 동작)
- [ ] 메시지 표시(`includes/messages.html`), 예: 없는 태그 안내
- [ ] 404/500 템플릿(DEBUG일 때 `/test404/`, `/test500/`도 확인), `favicon.ico` 리다이렉트(DEBUG)

### 2.2 홈 `/`
- [ ] 히어로 이미지, 히어로 텍스트, CTA 링크
- [ ] StreamField 본문
- [ ] 프로모 영역(이미지, 제목, 리치텍스트)
- [ ] 추천 섹션 1·2·3: 지정된 인덱스 페이지의 자식 항목 카드

### 2.3 일반 페이지 `/about/`
- [ ] 소개, 이미지, StreamField 본문

### 2.4 블로그 `/blog/`
- [ ] 목록: live BlogPage를 `date_published` 내림차순으로
- [ ] 태그 목록(`get_child_tags`, 중복 없이 정렬)
- [ ] **RoutablePage 경로** `/blog/tags/` (전체), `/blog/tags/<slug>/` (태그 필터)
- [ ] 없는 태그면 INFO 메시지를 띄우고 `/blog/`로 리다이렉트
- [ ] 미리보기(`serve_preview`) 동작
- [ ] 상세 `/blog/<slug>/`: 제목, 부제, 소개, 이미지, StreamField, 작성자(People 이미지와 이름), 게시일, 태그 링크

### 2.5 빵 `/breads/`
- [ ] 목록: live BreadPage를 `first_published_at` 내림차순, **12개씩 페이지네이션**, `?page=` 잘못된 값이면 1페이지, 범위 초과면 마지막 페이지
- [ ] 상세 `/breads/<slug>/`: 소개, 이미지, 본문, 원산지(Country), 종류(BreadType), 재료(BreadIngredient 다대다)

### 2.6 지점 `/locations/`
- [ ] 목록: live LocationPage를 제목순
- [ ] 상세 `/locations/<slug>/`: 주소, 본문, 요일별 영업시간(OperatingHours, 휴무 표시)
- [ ] **영업 중 여부** `is_open()` (서버 로컬 시각 기준, timezone naive 동작을 그대로 유지)
- [ ] **Google Maps 연동**: `lat_long`("위도,경도")을 분리해 지도 렌더링, `maps.googleapis.com/maps/api/js?key=…&callback=initMap`
- [ ] `lat_long` 형식 검증(`RegexValidator`, `invalid_lat_long`)

### 2.7 갤러리 `/gallery/`
- [ ] 선택한 Collection의 이미지 그리드(`gallery` 태그)

### 2.8 문의 폼 `/contact-us/`
- [ ] 관리자가 정의한 FormField 5개가 렌더링되고 CSRF 토큰 포함
- [ ] 제출 시 FormSubmission 저장, 이메일 발송(to/from/subject), 감사 페이지(`form_page_landing.html`, `thank_you_text`)
- [ ] 필수값 누락 시 에러 표시

### 2.9 검색 `/search/?q=&page=`
- [ ] DB 백엔드에서는 BlogPage, BreadPage, LocationPage만 검색(현재 하드코딩 동작)
- [ ] Elasticsearch 백엔드에서는 전체 live Page 검색
- [ ] 검색어 hit 기록(`Query.get(q).add_hit()`), 이 데이터는 검색 프로모션과 통계에 쓰인다
- [ ] 10개씩 페이지네이션, `q`가 없으면 빈 결과

### 2.10 이미지·문서·미디어
- [ ] 이미지 렌디션 URL과 크기(`{% image … fill-… %}` 등 필터 스펙 그대로)
- [ ] `/documents/<id>/<filename>` 문서 다운로드
- [ ] `/media/` 서빙(DEBUG일 때는 Django, 운영은 uwsgi `--static-map` 또는 S3/GCS)
- [ ] `/static/` (whitenoise와 `collectstatic`)

### 2.11 다국어
- [ ] en/de/ar 로케일 페이지 URL, `simple_translation`으로 만든 번역 페이지, ar의 RTL 표시

### 2.12 외부 연동 API (응답 형태를 그대로 유지)
- [ ] `GET /api/v2/pages/`: 목록, `?type=`, `?fields=`, `?child_of=`, `?search=`, `?limit=/offset=`, `?locale=`
- [ ] `GET /api/v2/pages/<id>/`: 상세(`meta`: type, detail_url, html_url, slug, first_published_at, locale 등)
- [ ] `GET /api/v2/pages/find/?html_path=`
- [ ] `GET /api/v2/images/`, `/api/v2/images/<id>/`
- [ ] `GET /api/v2/documents/`, `/api/v2/documents/<id>/`
- [ ] 라우터 네임스페이스 `wagtailapi`와 URL 경로 `/api/v2/`
- [ ] `GET /sitemap.xml`: 모든 live 페이지의 `loc`과 `lastmod`
- [ ] (나가는 연동) Google Maps JS API, oEmbed(EmbedBlock, 예: YouTube), SMTP(폼 이메일), Elasticsearch, S3/GCS(운영)

> 모델에 `api_fields`가 없으므로 API 응답에는 기본 필드와 `meta`만 나온다. 상위 버전에서 `meta`에 새 키가 **추가**되는 것은 허용하고, 기존 키의 **삭제·이름 변경·값 변경**은 회귀로 본다. 허용한 차이는 커밋 메시지에 기록한다.

---

## 3. 문제 리스트

### 3.1 보안 (알려진 취약점, 지원 종료)

| # | 항목 | 내용 |
|---|---|---|
| S1 | Django 4.0.10 | 2023-04에 EOL됐다. 그 뒤 나온 SQL injection, DoS, 경로 처리 관련 보안 패치를 받지 못한다 |
| S2 | Wagtail 2.16.3 | LTS 지원이 끝났다. 이후 관리자 XSS와 권한 우회 관련 보안 릴리스를 받지 못한다 |
| S3 | Python 3.10 | 2026-10에 EOL됐다 |
| S4 | Pillow 9.5.0 | 이미지 파싱 취약점이 남아 있다(예: CVE-2023-44271 DoS, CVE-2023-50447 임의 코드 실행, 번들 libwebp CVE-2023-4863). 업로드 이미지를 처리하므로 위험이 직접적이다 |
| S5 | jQuery 1.12.4 | CVE-2015-9251, CVE-2019-11358, CVE-2020-11022/11023 (XSS, prototype pollution) |
| S6 | Bootstrap 3.3.7 JS | CVE-2018-14040/14041/14042, CVE-2019-8331 (data 속성 XSS) |
| S7 | 운영 의존성 | boto3 1.9, botocore 1.12, elasticsearch 5.5.3, google-cloud-storage 1.20, django-storages 1.8, dj-database-url 0.4.1이 오래되어 업스트림 지원이 끝났다 |
| S8 | 하드코딩 시크릿 | `settings/base.py`에 `SECRET_KEY`와 `GOOGLE_MAP_API_KEY`가 있다(공개 원본 값). 레포를 public으로 바꾸거나 운영에 쓰면 키를 폐기하고 환경변수로 옮겨야 한다 |
| S9 | 위험한 기본값 | `base.py`는 `DEBUG=True`, `dev.py`는 `ALLOWED_HOSTS=['*']`, `production.py`는 `DJANGO_ALLOWED_HOSTS`의 기본값이 `'*'`이고 `SECRET_KEY`가 없으면 휘발성 키를 생성한다(재시작마다 세션 무효화) |
| S10 | debug_toolbar | `urls.py`가 DEBUG와 상관없이 `debug_toolbar`를 import하고 `__debug__/`를 항상 등록한다. 운영에서도 경로가 노출된다 |
| S11 | 폼 | 문의 폼에 스팸 방지(rate limit, captcha)가 없다. 현재 동작이므로 유지하되 기록해 둔다 |

### 3.2 묶인 의존성 (업그레이드를 막는 코드)

| # | 위치 | 문제 | 대상 버전에서 |
|---|---|---|---|
| D1 | 버전 핀 | `Django<4.1`, `wagtail<2.17`, `wagtailfontawesome<1.2`이 서로를 막고 있다 | 한 단계씩 올려야 한다: Wagtail 2.16 → 4.1 LTS → 5.2 LTS → 6.x → 7.x → 8.1 |
| D2 | `wagtail.core.*` import (urls, models, search views) | 5.0에서 제거됐다 | `wagtail.models`, `wagtail.fields`, `wagtail.urls`로 옮긴다 |
| D3 | `StreamFieldPanel`, `wagtail.admin.edit_handlers` | 3.0/4.0에서 제거됐다 | `wagtail.admin.panels.FieldPanel`로 바꾼다 |
| D4 | `StreamField(...)` | 4.x에서 `use_json_field`가 필요했고 이후 JSONField가 기본이 됐다 | **데이터 마이그레이션이 생긴다. 본문 데이터가 그대로인지 반드시 검증한다** |
| D5 | `wagtail.contrib.modeladmin` (`wagtail_hooks.py`) | 6.0에서 코어에서 제거됐다 | Snippets `SnippetViewSet`/`SnippetViewSetGroup`으로 옮기거나 외부 패키지 `wagtail-modeladmin`을 쓴다 |
| D6 | `wagtail.search.models.Query` | 5.0에서 제거됐다 | `wagtail.contrib.search_promotions.models.Query`로 옮기고 app을 추가한다. 기존 hit 데이터를 이전해야 한다 |
| D7 | `wagtailfontawesome`, `menu_icon='fa-*'` | 새 Wagtail 관리자(SVG 아이콘)와 맞지 않는다 | Wagtail 내장 아이콘이나 SVG 등록으로 바꾼다. 사이트 화면의 FA는 별도로 처리한다 |
| D8 | Elasticsearch 5 백엔드 | Wagtail이 ES5와 6 지원을 제거했다 | ES7 이상이나 OpenSearch로 옮기고 `elasticsearch` 클라이언트를 함께 올린다 |
| D9 | `simple_translation`, `locales` | 경로와 설정 변화가 있다 | 버전별 업그레이드 노트를 확인한다 |
| D10 | `BASE_DIR`의 `os.path`, `USE_L10N` 등 | Django 5와 6에서 제거·변경된 설정이 있다 | 설정을 정리한다(`STORAGES` dict로 이전 등) |
| D11 | `index.Indexed`, `search_fields` | 검색 인덱스 재생성이 필요하다 | `update_index`를 다시 돌리고 검색 결과를 비교한다 |
| D12 | `elasticsearch`, `uwsgi`, `psycopg2` | Python 3.12 휠과 호환성을 확인해야 한다 | psycopg 3, uwsgi 최신 또는 gunicorn으로 간다. 동작은 동일하게 유지한다 |
| D13 | 핀과 락 파일 | 범위 핀과 `==` 핀이 섞여 있고 lock 파일이 없다 | uv로 lock을 만들어 재현 가능하게 한다 |

### 3.3 지원 끝난 프런트

| # | 항목 | 내용 |
|---|---|---|
| F1 | Bootstrap 3.3.7 | 2019년에 EOL됐다. 템플릿 마크업이 BS3 클래스(`navbar`, `col-xs-*` 등)에 묶여 있다 |
| F2 | jQuery 1.12.4 | Bootstrap 3 JS가 의존한다. 메뉴 토글이 여기에 걸려 있다 |
| F3 | html5shiv, respond.js | IE8 폴리필이다. 의미가 없으니 제거 후보다 |
| F4 | 아이콘 | Glyphicons(BS3 전용)와 Font Awesome 4가 섞여 있다. `fa-twitter`는 브랜드가 바뀌었다 |
| F5 | 자산 관리 | 벤더 파일을 손으로 넣었고 npm이나 버전 표기가 없다 |
| F6 | 범위 결정 | 이번 목표는 **화면을 그대로** 두는 것이다. 프런트는 보안 패치 버전으로 교체하는 데 그치고, BS5 마크업 전환은 별도 단계로 분리한다 |

### 3.4 테스트 0개
- 원본에는 단위, 통합, E2E 테스트가 하나도 없었다. 그래서 **업그레이드 전에 기준점 테스트부터** 만들었다(6절).
- CI도 없다. `.travis.yml`은 Travis Docker push 전용이고 사실상 죽은 설정이다. 전체 회귀는 아직 로컬에서 `tools/impact.py --full --run`으로만 돈다.
- 관리자(Wagtail admin) 편집 기능은 이번 테스트 범위 밖이다(유저 화면과 외부 API만 대상).

### 3.5 기타 (최적의 프로젝트를 위해)

| # | 항목 | 내용 |
|---|---|---|
| E1 | `is_open()` | `datetime.now()`를 써서 timezone naive다. `USE_TZ`, 서버 TZ에 따라 결과가 달라진다. 동작은 유지하되 테스트에서 시각을 고정한다 |
| E2 | `lat_long` 파싱 | `split(",")` 결과를 strip하지 않아 공백이 있으면 깨질 수 있다. 현재 동작을 유지한다 |
| E3 | 검색 | DB 백엔드에서 모델을 하드코딩해 결과가 백엔드에 따라 다르다 |
| E4 | `BreadsIndexPage.paginate` | 모델 안에 페이지네이션 로직이 중복되어 있다(검색 뷰와 같은 코드) |
| E5 | 배포 파일 | Vagrant, Travis, Gitpod, Heroku `app.json`, `runtime.txt`, Dockerfile이 각각 다른 Python 버전과 방식을 가정한다. Python 3.12로 통일해야 한다 |
| E6 | 린트와 포맷 | `setup.cfg`의 flake8 설정뿐이다. ruff 도입 후보 |
| E7 | 문서 | `readme.md`가 Python 3.9와 virtualenv 기준이다 |
| E8 | 관측성 | 로깅 설정이 없다 |
| E9 | 영업 중 표시의 요일 코드 | 저장값 `TUES`/`THUR`와 `strftime('%a')`의 `TUE`/`THU`가 달라 **화·목은 늘 '닫힘'**으로 나온다. 테스트 `LOC-03-boundary-tuesday-legacy-day-code`가 이 동작을 고정한다 |
| E10 | 블로그 태그 링크 | 태그 링크가 `/blog/tags/<slug>`(끝 슬래시 없음)로 나가 매번 301을 한 번 거친다(`BLOG-03`) |
| E11 | 문의 폼 오류 표시 | 템플릿이 제목(`subject`) 오류 문구만 보여 준다. 이메일 형식이나 빈 본문 오류는 폼만 다시 보이고 문구가 없다(`FORM-03`) |
| E12 | 미사용 템플릿 | `search/search_box.html`(파라미터 이름이 `query`라 뷰의 `q`와 다르다), `tags/sidebar_menu.html`, `tags/table_of_contents_menu.html`을 어디서도 쓰지 않는다(`features.json` inert) |
| E13 | 검색 결과 | DB 백엔드에서는 About 등 일반 페이지가 검색되지 않는다(`SEARCH-01-boundary-about-page-not-searched`) |
| E14 | 검색 오탐(**Wagtail 4.1에서 해소, 사용자 승인**) | 레거시 검색은 id가 같은 다른 타입 객체의 인덱스를 섞었다(이미지 39 "Rye Bread" → 빵 39 Bagel). 그래서 `bread`·`rye` 검색에 Bagel이 나왔다. 4.1부터 나오지 않으며, 기대값을 바꾸고 `SEARCH-01-boundary-image-title-not-leaking`으로 지킨다 |
| E15 | fixture의 폼 제출 데이터(**Wagtail 5.0 단계에서 해소**) | `bakerydemo.json`의 `form_data`가 JSON 문자열이었다. Wagtail 3.0+의 JSON 컬럼에 새로 적재하면 문자열로 들어가 관리자 폼 제출 목록이 500 오류였다. fixture를 객체로 바꿨다(내용 동일). 기존 DB는 migrate가 변환하므로 영향이 없다 |

---

## 4. 달성 조건 (Definition of Done)

| # | 조건 | 검증 방법 |
|---|---|---|
| 1 | **Wagtail 8.1 · Django 6 · Python 3.12로 돈다** | `.venv`가 Python 3.12이고, `python -c "import django, wagtail; print(django.VERSION, wagtail.__version__)"`, `manage.py check --deploy`(production 설정), `makemigrations --check`, `migrate`가 모두 성공한다. `runserver`로 실제 기동을 확인한다 |
| 2 | **유저가 쓰는 기능이 그대로다** | `tests/functional`의 기능 테스트(LAYOUT·HOME·PAGE·STREAM·BLOG·BREAD·LOC·GALLERY·FORM·SEARCH·MEDIA)가 **수정 없이** 통과한다. 주요 화면은 사람이 브라우저로 한 번 더 본다 |
| 3 | **외부 연동 API 응답과 DB 데이터가 그대로다** | `tests/api`(API-01–04)가 기준점 스냅샷(`tests/snapshots/api`, `sitemap`)과 일치한다(허용 차이는 2.12 규칙). `tests/data`(DATA-01)가 통과하고, 실제 작업본 DB는 `tools/db_snapshot.py compare tests/snapshots/db/workdb-legacy.json <업그레이드 후 덤프>`가 일치한다 |
| 4 | **기준점과 올린 결과가 커밋되어 있다** | ① 기준점 커밋: 레거시 상태에 회귀 테스트와 스냅샷을 추가하고 통과시킨 커밋. ② 업그레이드 커밋: 같은 테스트가 수정 없이 통과하는 커밋. 둘 다 `origin`에 push한다 |

---

## 5. 작업 규칙

1. **기준점 먼저**: 레거시 환경(Python 3.10, Django 4.0, Wagtail 2.16)에서 `load_initial_data`로 데이터를 넣고 회귀 테스트와 스냅샷을 만든다. 전부 통과하면 커밋한다.
2. **한 단계씩**: Wagtail LTS 경로를 따라 한 단계 올릴 때마다 `migrate`와 테스트를 통과시키고 커밋한다. 단계를 건너뛰지 않는다.
3. **테스트는 고치지 않는다**: 업그레이드 중 기준점 테스트를 수정해야 한다면, 그건 동작이 바뀌었다는 뜻이다. 이유를 커밋 메시지에 남기고 사용자 확인을 받는다.
4. **동작 변경 금지**: 3.5의 E 항목은 기록만 한다. 고치려면 별도 작업으로 분리한다.
5. **비밀 값**: 새로운 시크릿을 코드에 넣지 않는다. push 전에 보안 점검을 한다.
6. **도구**: 패키지는 `uv pip`나 `uv lock`으로 관리한다(`.venv`에 pip 없음). 셸은 Windows PowerShell 또는 Git Bash를 쓴다.
7. **변경 중에는 선별 실행**: 코드를 바꿀 때마다 `tools/impact.py --run`으로 영향받는 테스트만 돌린다.
8. **병합·커밋 전에는 전체 회귀**: `tools/impact.py --full --run`이 전부 통과해야 커밋하고 병합한다.
9. **스냅샷은 기준점에서만 뜬다**: 업그레이드 중에 `--snapshot-update`를 쓰지 않는다.

---

## 6. 테스트 체계

상세 기준은 `tests/README.md`에 있다. 요약은 다음과 같다.

| 항목 | 위치 | 요약 |
|---|---|---|
| 기능 ID와 소스 매핑 | `tests/features.json` | 34개 기능(`LAYOUT-01`…`HARNESS-01`), 기능→소스 매핑, global·ignore·inert 규칙 |
| 기능→테스트 매핑 | 각 테스트의 `@pytest.mark.feature` | `tools/impact.py map`으로 조회한다 |
| Given–When–Then | 테스트 본문의 `# Given / # When / # Then` | 외부에서 관측되는 결과만 검증한다 |
| Fixture | `tests/conftest.py` | 세션당 한 번 `load_initial_data`, 테스트마다 롤백, `at_time`으로 시각 고정 |
| Factory | `tests/support/factories.py` | 이미지, 문서, 원산지·종류·재료, 사람, 빵·블로그·지점 페이지 |
| Parameterized | `tests/support/cases.py` | `Case(id, kind=normal·boundary·error, given, expect)` |
| 영향 분석 | `tools/impact.py` | Git Diff → 정적 의존 그래프 → 기능 → 테스트. 불명확하면 전체를 돌린다 |
| 하네스 | `tests/harness/` | 공통 기준 위반과 매핑 누락을 잡는다 |

---

## 7. 업그레이드 진행

공식 가이드(docs.wagtail.org `releases/upgrading`)대로 **기능 릴리스를 하나씩** 올린다. 단계마다 다음을 확인하고 커밋한다.
- 회귀 테스트 전체 통과
- `makemigrations --check`
- `tools/db_snapshot.py check tests/snapshots/db/workdb-legacy.json` 일치
- Wagtail 폐기 경고(`python -Wa -m pytest`)

| 단계 | Python | Django | Wagtail | 상태 | 주요 변경 |
|---|---|---|---|---|---|
| 기준점 | 3.10 | 4.0.10 | 2.16.3 | 완료(`main`) | 회귀 테스트 178개 |
| 1 | 3.10 | 4.0.10 | 3.0.3 | 완료 | `wagtail.core`→`wagtail`, `edit_handlers`→`panels`, `FieldPanel` 통일, StreamField `use_json_field`, `WAGTAILADMIN_BASE_URL`, wagtailfontawesome 1.2.1 + setuptools 고정 |
| 2 | 3.10 | 4.0.10 | 4.0.4 | 완료 | 코드 변경 없음 |
| 3 | 3.10 | 4.0.10 | 4.1.9 LTS | 완료 | 검색 오탐 해소(E14, 테스트 기대값 변경 승인) |
| 4 | 3.10 | 4.1.13 | 4.1.9 | 완료 | django-taggit 3.1(2.x는 Django 4.1에서 태그 경로가 깨짐) |
| 5 | 3.10 | 4.1.13 | 5.0.5 | 완료 | wagtailfontawesome 제거(D7): 사이트용 FA 4.7 CSS·폰트를 static에 동일 파일로 두고, 관리자·블록 아이콘은 내장 SVG로. `Query` → `wagtail.contrib.search_promotions`(D6, 기존 DB는 Wagtail 마이그레이션이 복사, fixture는 모델 라벨 변경). fixture `form_data` 객체화(E15) |
| 6 | 3.10 | 4.2.30 LTS | 5.0.5 | 완료 | `USE_L10N` 제거, production `STORAGES`(Django 5.1에서 옛 설정 삭제) |
| 7 | 3.10 | 4.2.30 | 5.1.3 | 완료 | ModelAdmin → `SnippetViewSet`/`SnippetViewSetGroup`(D5). 관리자 주소 `/admin/<앱>/<모델>/` → `/admin/snippets/<앱>/<모델>/`. People 검색 인덱스에 직함·자동완성. DB 스냅샷 정규화(권한 자연 키, 페이지 권한 용어) + 기준점을 레거시 환경에서 다시 뜸 |
| 8 | 3.10 | 4.2.30 | 5.2.8 LTS | 완료 | 코드 변경 없음(django-filter 23.5) |
| 9 | **3.12.16** | 4.2.30 | 5.2.8 | 완료 | 가상환경 `.venv312`, `runtime.txt` 3.12.16. 코드 변경 없음 |
| 10 | 3.12.16 | 4.2.30 | 6.0.6 | 완료 | fixture 페이지 권한 `permission_type` → `permission` 자연 키, `use_json_field` 제거, taggit 상한 해제(5.0.1). **작업본 DB는 5.2 경유 필수**(아래) |
| 11 | 3.12.16 | 4.2.30 | 6.1.3 → 6.2.4 → 6.3.8 LTS | 완료 | 코드 변경 없음 |
| 12 | 3.12.16 | **5.2.20 LTS** | 6.3.8 | 완료 | django-debug-toolbar 8.0, 운영 의존성 갱신(django-storages 1.14·whitenoise 6·dj-database-url 2 등) |
| 남음 | | 6.0 | 6.4 → 7.0 LTS → 7.1 → 7.2 → 7.3 → 7.4 LTS → 8.0 → 8.1 | 예정 | 아래 '남은 작업' |

**작업 환경**: `.venv`는 레거시 기준점(`main`)용으로 그대로 두고, 업그레이드는 `.venv-upgrade`(Python 3.10, 단계 1–8)와 `.venv312`(Python 3.12, 단계 9부터)에서 한다(둘 다 git 제외). 업그레이드 브랜치에서는 레거시 `.venv`로 서버를 띄울 수 없다(import 경로가 바뀜). 레거시 서버가 필요하면 `main`을 체크아웃한다.

**작업본 DB에 적용하는 절차**(사본으로 먼저 `check`):
1. DB 백업
2. **Wagtail 5.2 경유 migrate**: 5.2 단계 커밋(`dddfacb`)의 코드와 Wagtail 5.2 환경에서 먼저 `manage.py migrate`. Wagtail 6.0은 검색어 기록 복사 마이그레이션(`wagtailsearchpromotions 0004_copy_queries`)을 no-op으로 바꾸고 옛 테이블을 지운다. 그래서 레거시 DB를 6.x 이상 코드로 바로 migrate하면 **검색어 기록과 일별 hit이 사라진다**(DB check로 확인). 검증: `tools/db_snapshot.py check tests/snapshots/db/workdb-legacy.json <5.2 경유 DB>`
3. 목표 판 코드에서 `manage.py migrate`
4. `manage.py rebuild_references_index` (Wagtail 4.1 필수: 이미지·문서 사용처 집계)
5. `manage.py update_index`(검색 인덱스)

**남은 작업**(2026-12-10 중단 시점, 브랜치 `upgrade-wagtail-v8.1`)
1. Wagtail 6.4: 검색 인덱스 갱신이 백그라운드 작업(on_commit)이 된다 → 트랜잭션 안에서 글을 만들고 검색하는 SEARCH-02 등이 영향을 받을 수 있다
2. Wagtail 7.0 LTS: 스니펫 메뉴가 자체 메뉴가 없는 것만 보인다(`WAGTAILSNIPPETS_MENU_SHOW_ALL`), ModelViewSet 주소 형식 변경
3. Wagtail 7.2: `WAGTAILSEARCH_BACKENDS['default']['INDEX']` 폐기(8.0 삭제) → 제거. 검색이 django-modelsearch 로 위임
4. Wagtail 7.3: fixture 의 페이지에 `locale` 을 명시해야 한다. 이 단계에서 Django 6.0 으로
5. Wagtail 7.4 LTS(Django 4.2 지원 종료), 8.0(AVIF·WebP 변환 기본값, 리스트 버튼 클래스 삭제), 8.1(i18n 사이트맵에 다른 언어·alternate 링크)
6. 결정 필요: 운영 검색엔진(D8). production.py 는 ES5 설정이라 Wagtail 6+ 에서 동작하지 않는다
7. 배포 설정 정리(E5): Dockerfile(python:3.9)·Vagrant·Gitpod·Travis
8. 마무리: 단계마다 회귀 테스트·DB check(5.2 경유본)·관리자 점검, 달성 조건 4절 확인, 브랜치 push·병합

