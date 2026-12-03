from datetime import datetime, timedelta, timezone

from personal_agent.atlas_feeds import VIDEO_CHANNELS, disaster_signals, earthquake_signals, video_signals


NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)


def test_video_feed_uses_original_publish_time_and_excludes_premieres():
    channel = next(row for row in VIDEO_CHANNELS if row[0] == 'NASA')

    def entry(code, hours_ago, views):
        return f'''<entry><yt:videoId>{code}</yt:videoId><yt:channelId>{channel[1]}</yt:channelId>
            <title>Space technology briefing</title><published>{NOW - timedelta(hours=hours_ago):%Y-%m-%dT%H:%M:%S}Z</published>
            <updated>2026-12-03T12:00:00Z</updated>
            <media:group><media:community><media:statistics views="{views}"/></media:community></media:group></entry>'''

    raw = f'''<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015"
      xmlns:media="http://search.yahoo.com/mrss/"><yt:channelId>{channel[1][2:]}</yt:channelId>
      {entry('1ValidVideo', 72, 4000)}{entry('2OldestClip', 73, 4000)}
      {entry('3FutureClip', -1, 4000)}{entry('4NewPremire', 2, 0)}</feed>'''
    rows = list(video_signals(raw, channel, NOW))
    assert [row['video_id'] for row in rows] == ['1ValidVideo']
    assert rows[0]['url'] == 'https://www.youtube.com/watch?v=1ValidVideo'
    assert rows[0]['place'].endswith('manba joylashuvi')


def test_earthquake_signals_keep_coordinates_and_filter_stale_or_invalid_points():
    def quake(code, hours_ago, lon, lat):
        return {'id': code, 'geometry': {'coordinates': [lon, lat, 10]},
                'properties': {'time': (NOW - timedelta(hours=hours_ago)).timestamp() * 1000, 'mag': 5.5, 'place': 'Indoneziya'}}

    rows = earthquake_signals({'features': [quake('fresh', 60, 120.5, -8.6), quake('old', 73, 120, -8),
                                           quake('invalid', 1, 300, -8)]}, NOW)
    assert [(row['id'], row['lat'], row['lon']) for row in rows] == [('usgs:fresh', -8.6, 120.5)]


def test_gdacs_filters_alert_level_and_uses_georss_order():
    def entry(level):
        return f'''<item><guid>FL100</guid><title>Flood alert</title><gdacs:eventtype>FL</gdacs:eventtype>
            <gdacs:alertlevel>{level}</gdacs:alertlevel><pubDate>Thu, 03 Dec 2026 11:00:00 GMT</pubDate>
            <georss:point>-4.57 103.92</georss:point><link>http://www.gdacs.org/report.aspx?eventid=100</link></item>'''

    raw = f'''<rss xmlns:gdacs="http://www.gdacs.org" xmlns:georss="http://www.georss.org/georss"><channel>
      {entry('Orange')}{entry('Green')}</channel></rss>'''
    rows = list(disaster_signals(raw, NOW))
    assert len(rows) == 1
    assert (rows[0]['lat'], rows[0]['lon'], rows[0]['topic']) == (-4.57, 103.92, 'Suv toshqini')
    assert rows[0]['url'].startswith('https://www.gdacs.org/')
