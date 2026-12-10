"""지점: 목록, 상세, 영업 중 표시, Google 지도, 좌표 검증."""
import pytest
from django.core.exceptions import ValidationError

from tests.support.cases import Case, cases
from tests.support.factories import LocationPageFactory
from tests.support.web import assert_ok, assert_shows, visit

LOCATIONS = [('Akranes', '/locations/akranes/', '64.3214253,-22.0674947'),
             ('Hof', '/locations/new-york/', '63.9095213,-16.7093877'),
             ('Höfn', '/locations/hofn/', '64.2518583,-15.2037097'),
             ('Reykjavik', '/locations/reykjavik/', '64.144018, -21.950953'),
             ('Selfoss', '/locations/wellington/', '63.9375899, -21.0419085'),
             ('Vik', '/locations/london/', '63.419061,-19.0064982')]
MAPS_KEY = 'AIzaSyD31CT9P9KxvNUJOwDq2kcFEIG8ADgaFgw'
# 테스트용 지점: 월·화 09–17, 토 휴무, 일 기록 없음
HOURS = [('MON', '09:00', '17:00'), ('TUES', '09:00', '17:00'), ('SAT', None, None, True)]


@pytest.mark.feature('LOC-01')
def test_location_index_lists_locations_by_title_with_map_links(client):
    # Given: 데모 지점 6개
    # When: 지점 목록을 연다
    screen = visit(client, '/locations/')
    # Then: 제목순, 주소, 상세 링크와 Google 지도 링크
    assert_ok(screen)
    assert screen.texts('h1.location-list-title') == [t for t, _, _ in LOCATIONS]
    expected = []
    for _, url, lat_long in LOCATIONS:
        expected += [url, f'https://google.com/maps/?q={lat_long}']
    assert screen.hrefs('main a') == expected
    assert 'Laugavegur 36, 101 Reykjavík, Iceland' in screen.texts('address')


@pytest.mark.feature('LOC-02')
def test_location_detail_shows_address_and_opening_hours(client, at_time):
    # Given: 데모 지점 Reykjavik
    # When: 연다
    with at_time('2024-01-01 07:00'):
        screen = visit(client, '/locations/reykjavik/')
    # Then: 제목, 요일별 영업시간(휴무 포함), 주소
    assert_ok(screen)
    assert screen.texts('main h1') == ['Reykjavik']
    assert_shows(screen, 'Opening hours', 'Address')
    assert screen.texts('time') == ['MON : 9 a.m. - 6 p.m.', 'TUES : 9 a.m. - 8 p.m.', 'WED : 6 a.m. - 6 p.m.',
                                    'THUR : 9 a.m. - 10 p.m.', 'FRI : 9 a.m. - 6 p.m.', 'SAT : 9 a.m. - 1 p.m.',
                                    'SUN : Closed']
    assert screen.texts('address') == ['Laugavegur 36, 101 Reykjavík, Iceland']


@pytest.mark.feature('LOC-03')
@cases(
    Case('LOC-03-normal-monday-inside-hours', 'normal', given={'now': '2024-01-01 10:00'}, expect={'open': True}),
    Case('LOC-03-boundary-monday-opening-minute', 'boundary', given={'now': '2024-01-01 09:00'}, expect={'open': True}),
    Case('LOC-03-boundary-monday-closing-minute', 'boundary', given={'now': '2024-01-01 17:00'}, expect={'open': True}),
    Case('LOC-03-boundary-monday-before-opening', 'boundary', given={'now': '2024-01-01 08:59'}, expect={'open': False}),
    Case('LOC-03-boundary-monday-after-closing', 'boundary', given={'now': '2024-01-01 17:01'}, expect={'open': False}),
    # 레거시 특성: 요일 코드 TUES/THUR 가 strftime('%a') 의 TUE/THU 와 달라 화·목은 늘 '닫힘'으로 나온다(agents.md 3.5 E1)
    Case('LOC-03-boundary-tuesday-legacy-day-code', 'boundary', given={'now': '2024-01-02 10:00'}, expect={'open': False}),
    Case('LOC-03-error-saturday-marked-closed', 'error', given={'now': '2024-01-06 10:00'}, expect={'open': False}),
    Case('LOC-03-error-sunday-no-hours', 'error', given={'now': '2024-01-07 10:00'}, expect={'open': False}),
)
def test_location_open_now_message(client, at_time, case):
    # Given: 월·화 09–17, 토 휴무인 지점
    location = LocationPageFactory(title='Clock Bakery', hours=HOURS)
    # When: 정해진 시각에 연다
    with at_time(case.given['now']):
        screen = visit(client, location.url)
    # Then: 영업 중/종료 문구
    message = 'This location is currently open' if case.expect['open'] else 'Sorry, this location is currently closed'
    assert screen.texts('.stand-first') == [message]


@pytest.mark.feature('LOC-04')
def test_location_detail_loads_google_map_at_coordinates(client):
    # Given: 좌표 64.144018, -21.950953 인 Reykjavik
    # When: 연다
    screen = visit(client, '/locations/reykjavik/')
    # Then: 지도 영역, Google Maps JS(키·콜백), 그 좌표로 그리는 initMap
    assert screen.soup.select_one('#map') is not None
    assert f'https://maps.googleapis.com/maps/api/js?key={MAPS_KEY}&callback=initMap' in screen.srcs('script')
    inline = ' '.join(s.string or '' for s in screen.soup.select('script:not([src])'))
    assert 'function initMap()' in inline
    assert inline.count('lat: 64.144018') == 2 and inline.count('lng:  -21.950953') == 2
    assert "title: 'Reykjavik'" in inline


@pytest.mark.feature('LOC-05')
@cases(
    Case('LOC-05-normal-no-space', 'normal', given={'lat_long': '64.144018,-21.950953'}, expect={'valid': True}),
    Case('LOC-05-normal-with-space', 'normal', given={'lat_long': '64.144018, -21.950953'}, expect={'valid': True}),
    Case('LOC-05-boundary-integers', 'boundary', given={'lat_long': '0,0'}, expect={'valid': True}),
    Case('LOC-05-boundary-max-length', 'boundary', given={'lat_long': '-89.1234567890123,-179.1234567890123'},
         expect={'valid': True}),
    Case('LOC-05-error-too-long', 'error', given={'lat_long': '-89.12345678901234,-179.1234567890123'},
         expect={'valid': False, 'code': 'max_length'}),
    Case('LOC-05-error-single-number', 'error', given={'lat_long': '64.144018'},
         expect={'valid': False, 'code': 'invalid_lat_long'}),
    Case('LOC-05-error-semicolon', 'error', given={'lat_long': '64.1;-21.9'}, expect={'valid': False, 'code': 'invalid_lat_long'}),
    Case('LOC-05-error-text', 'error', given={'lat_long': 'north, west'}, expect={'valid': False, 'code': 'invalid_lat_long'}),
    Case('LOC-05-error-empty', 'error', given={'lat_long': ''}, expect={'valid': False, 'code': 'blank'}),
)
def test_location_coordinates_validation(case):
    # Given: 지점 페이지
    location = LocationPageFactory()
    # When: 좌표를 바꾸고 저장 전 검증한다(관리자 편집 화면이 하는 검증)
    location.lat_long = case.given['lat_long']
    # Then: 형식이 맞으면 통과, 아니면 lat_long 오류
    if case.expect['valid']:
        location.full_clean()
        return
    with pytest.raises(ValidationError) as err:
        location.full_clean()
    codes = [e.code for e in err.value.error_dict['lat_long']]
    assert case.expect['code'] in codes
