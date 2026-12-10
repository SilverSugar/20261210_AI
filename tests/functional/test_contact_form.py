"""문의 폼: 표시, 제출(저장·메일·감사 페이지), 검증 오류."""
import pytest
from django.test import Client

from tests.support.cases import Case, cases
from tests.support.factories import demo_page
from tests.support.observe import form_submissions
from tests.support.web import assert_ok, assert_shows, submit, visit

VALID = {'subject': 'Rye order', 'your_name': 'Ada', 'your_email': 'ada@example.com', 'purpose': 'Question',
         'body': 'Do you bake rye on Sundays?'}


@pytest.mark.feature('FORM-01')
def test_contact_form_shows_fields(client):
    # Given: 관리자가 정의한 필드 5개의 문의 페이지
    # When: 연다
    screen = visit(client, '/contact-us/')
    form = screen.soup.select_one('main form')
    # Then: POST 폼, CSRF 토큰, 필드(라벨·형식·기본값·선택지·도움말)
    assert_ok(screen)
    assert (form.get('action'), form.get('method').upper()) == ('/contact-us/', 'POST')
    assert form.select_one('input[name=csrfmiddlewaretoken]').get('value')
    assert [lbl.get_text(strip=True) for lbl in form.select('label')] == \
        ['Subject', 'Your Name', 'Your Email', 'Purpose', 'Body']
    fields = [(el.name, el.get('name'), el.get('type')) for el in form.select('input,select,textarea')
              if el.get('name') and el.get('name') != 'csrfmiddlewaretoken']
    assert fields == [('input', 'subject', 'text'), ('input', 'your_name', 'text'), ('input', 'your_email', 'email'),
                      ('select', 'purpose', None), ('textarea', 'body', None)]
    assert form.select_one('input[name=your_email]').get('value') == 'you@example.com'
    assert [o.get_text() for o in form.select('select[name=purpose] option')] == ['Comment', 'Question', 'Feedback']
    assert screen.texts('form .help') == ["What's on your mind?"]
    assert form.select_one('[type=submit]') is not None


@pytest.mark.feature('FORM-02')
def test_contact_form_submission_saves_mails_and_thanks(mailoutbox):
    # Given: CSRF 검사를 하는 브라우저와 문의 페이지
    browser = Client(enforce_csrf_checks=True)
    token = visit(browser, '/contact-us/').soup.select_one('input[name=csrfmiddlewaretoken]').get('value')
    page = demo_page('/home/contact-us/')
    before = len(form_submissions(page))
    # When: 올바른 값으로 제출한다
    screen = submit(browser, '/contact-us/', dict(VALID, csrfmiddlewaretoken=token))
    # Then: 감사 페이지, 제출 저장, 담당자에게 메일 1통
    assert_ok(screen)
    assert_shows(screen, "Thanks! We've received your message and will get back to you shortly.")
    saved = form_submissions(page)
    assert len(saved) == before + 1
    assert saved[-1].get_data()['subject'] == 'Rye order'
    assert len(mailoutbox) == 1
    mail = mailoutbox[0]
    assert (mail.subject, mail.to, mail.from_email) == \
        ('Contact message from Wagtail Demo site', ['us@example.com'], 'you@example.com')
    for label, key in [('Subject', 'subject'), ('Your Name', 'your_name'), ('Your Email', 'your_email'),
                       ('Purpose', 'purpose'), ('Body', 'body')]:
        assert f'{label}: {VALID[key]}' in mail.body


@pytest.mark.feature('FORM-02')
def test_contact_form_rejects_post_without_csrf_token(mailoutbox):
    # Given: CSRF 검사를 하는 브라우저
    browser = Client(enforce_csrf_checks=True)
    page = demo_page('/home/contact-us/')
    before = len(form_submissions(page))
    # When: 토큰 없이 제출한다
    screen = submit(browser, '/contact-us/', VALID)
    # Then: 403, 저장·메일 없음
    assert screen.status == 403
    assert len(form_submissions(page)) == before and mailoutbox == []


@pytest.mark.feature('FORM-03')
@cases(
    Case('FORM-03-error-missing-subject', 'error', given={'change': {'subject': ''}},
         expect={'shown_error': 'This field is required.'}),
    Case('FORM-03-error-missing-body', 'error', given={'change': {'body': ''}}, expect={'shown_error': None}),
    Case('FORM-03-error-bad-email', 'error', given={'change': {'your_email': 'not-an-email'}}, expect={'shown_error': None}),
    Case('FORM-03-error-unknown-purpose', 'error', given={'change': {'purpose': 'Spam'}}, expect={'shown_error': None}),
    Case('FORM-03-boundary-subject-max-length', 'boundary', given={'change': {'subject': 'x' * 256}},
         expect={'shown_error': 'Ensure this value has at most 255 characters (it has 256).'}),
)
def test_contact_form_invalid_input_redisplays_form_without_saving(client, mailoutbox, case):
    # Given: 문의 페이지
    page = demo_page('/home/contact-us/')
    before = len(form_submissions(page))
    # When: 값 하나가 잘못된 채 제출한다
    screen = submit(client, '/contact-us/', dict(VALID, **case.given['change']))
    # Then: 같은 폼이 다시 보이고(입력값 유지), 저장·메일 없음. 화면에 문구로 보이는 오류는 제목(subject) 오류뿐이다(레거시 특성)
    assert_ok(screen)
    assert screen.soup.select_one('main form input[name=subject]') is not None
    assert "Thanks!" not in screen.text
    assert len(form_submissions(page)) == before and mailoutbox == []
    alerts = screen.texts('[role=alert]')
    assert alerts == ([case.expect['shown_error']] if case.expect['shown_error'] else [])
    kept = screen.soup.select_one('main form textarea[name=body]').get_text().strip()
    assert kept == dict(VALID, **case.given['change'])['body']
