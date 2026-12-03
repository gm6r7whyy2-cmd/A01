import json
from datetime import datetime, timezone
from email.utils import format_datetime

from hermes_personal_agent import trend_radar as radar


def test_search_feed_marks_country_and_keeps_source_metric():
    stamp = format_datetime(datetime.now(timezone.utc))
    raw = f'''<rss xmlns:ht="https://trends.google.com/trending/rss"><channel><item>
      <title>O‘zbekiston shaxmat</title><ht:approx_traffic>500+</ht:approx_traffic>
      <pubDate>{stamp}</pubDate><link>https://trends.google.com/trending/rss?geo=UZ</link>
      </item><item><title>Old news</title><pubDate>Tue, 1 Dec 2020 12:00:00 +0000</pubDate></item>
      </channel></rss>'''.encode()
    row, = radar.search_rows('UZ', raw)
    assert (row['market'], row['metric']) == ('UZ', '500+ qidiruv')
    assert row['url'].endswith('&gl=UZ')
    assert radar.allowed_link(row['url'])


def test_world_overview_deduplicates_without_summing_search_volumes():
    rows = [{'title': 'Mavzu A', 'market': 'US', 'at': 'today', 'metric': '500+'},
            {'title': 'MAVZU  A', 'market': 'GB', 'at': 'today', 'metric': '1000+'}]
    row, = radar.search_overview([{'rows': [row]} for row in rows])
    assert row['markets'] == ['US', 'GB']
    assert row['note'] == '2 mamlakatda'
    assert not row['metric']


def test_radar_preserves_last_good_results_during_partial_outage(monkeypatch):
    clock = [1000]
    monkeypatch.setattr(radar.time, 'monotonic', lambda: clock[0])
    state = radar.TrendRadar()
    good = radar.Source('good', 'Ochilgan', lambda: [{'title': 'Shaxmat', 'market': 'UZ'}])
    now_failing = {'active': False}

    def fetch_other():
        if now_failing['active']:
            raise OSError('Fixture unavailable')
        return [{'title': 'Texnologiya', 'market': 'UZ'}]

    other = radar.Source('other', 'Vaqtincha', fetch_other)
    monkeypatch.setattr(state, 'sources', lambda scope: [('search', good), ('search', other)])
    assert len(state.snapshot('UZ')['sections'][0]['groups'][0]['rows']) == 2
    now_failing['active'] = True
    clock[0] += 61
    group, = state.snapshot('UZ', force=True)['sections'][0]['groups']
    assert len(group['rows']) == 2
    assert group['sources'][0]['error'] is False
    assert group['sources'][1]['error'] is True and group['sources'][1]['at']
    clock[0] += radar.LAST_GOOD_SECONDS
    group, = state.snapshot('UZ', force=True)['sections'][0]['groups']
    assert {row['title'] for row in group['rows']} == {'Shaxmat'}


def test_public_telegram_chart_only_uses_channel_links():
    fixture = b'''<script type="application/ld+json">
      {"@type":"ItemList","itemListElement":[
        {"name":"Example &amp; updates","url":"https://uz.search-t.me/channel/example_uz"},
        {"name":"Unrelated","url":"https://uz.search-t.me/promo"}]}
      </script>'''
    row, = radar.telegram_rows(fixture)
    assert row == {'title': 'Example & updates', 'url': 'https://t.me/example_uz', 'metric': '@example_uz'}
    assert not radar.allowed_link('https://trends24.in@unexpected.example/')
    assert not radar.allowed_link('http://trends24.in/')


def test_tiktok_chart_uses_opt_in_api_and_opens_hashtag(monkeypatch):
    def response(url, *, params, headers):
        assert url.endswith('discovery/trending_list/')
        assert params['country_code'] == 'JP' and params['date_range'] == '7DAY'
        assert headers['Access-Token'] == 'fixture-key'
        return json.dumps({'code': 0, 'data': {'list': [{'hashtag_name': '#sakura'}]}}).encode()

    monkeypatch.setattr(radar, 'request_bytes', response)
    row, = radar.tiktok_rows('JP', 'fixture-key', '123')
    assert row == {'title': '#sakura', 'url': 'https://www.tiktok.com/tag/sakura', 'publisher': 'Yaponiya'}
    assert radar.allowed_link(row['url'])
