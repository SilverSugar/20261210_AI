"""화면 밖에서 관측되는 결과(저장된 폼 제출, 검색어 기록, 미디어 파일) 조회 — 관리자 화면이 보여 주는 것과 같은 데이터.

버전에 따라 모델 위치가 바뀌는 것(검색어 기록 등)은 여기서만 흡수한다. 테스트는 이 함수만 쓴다.
"""
import os

from django.apps import apps
from django.conf import settings


def _model(*labels):
    for label in labels:
        try:
            return apps.get_model(label)
        except LookupError:
            continue
    raise LookupError(labels)


def form_submissions(page):
    model = _model('wagtailforms.FormSubmission')
    return list(model.objects.filter(page=page).order_by('pk'))


def search_hits(term):
    """관리자 '검색어' 보고서의 누적 hit 수."""
    query_model = _model('wagtailsearchpromotions.Query', 'wagtailsearch.Query')
    query = query_model.objects.filter(query_string=term.lower().strip()).first()
    return query.hits if query else 0


def media_file(url):
    """'/media/…' URL → 디스크 경로(존재 여부 확인용)."""
    assert url.startswith(settings.MEDIA_URL), url
    return os.path.join(settings.MEDIA_ROOT, *url[len(settings.MEDIA_URL):].split('/'))
