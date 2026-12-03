"""Public geography and video feeds used by the desktop atlas."""

import math
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from xml.etree import ElementTree

from .observations import fetch, request

ATOM = '{http://www.w3.org/2005/Atom}'
YOUTUBE = '{http://www.youtube.com/xml/schemas/2015}'
MEDIA = '{http://search.yahoo.com/mrss/}'
VIDEO_ID = r'[A-Za-z0-9_-]{11}'

# Locations indicate the publisher or organization behind each channel.
VIDEO_CHANNELS = (
    ('The Verge', 'UCddiUEpeqJcYeBxX1IVBKvQ', 'Nyu-York', 40.73, -73.99),
    ('CNET', 'UCOmcA3f_RrH6b9NmcNa4tdg', 'San-Fransisko', 37.77, -122.42),
    ('TechCrunch', 'UCCjyq_K1Xwfg8Lndy7lKMpA', 'San-Fransisko', 37.79, -122.40),
    ('DW Shift', 'UCB4x7sPXy30bRblHS9QNEQQ', 'Berlin', 52.52, 13.39),
    ('CNA Insider', 'UC_Lnb8ZHqqgLbp-7hltuT9w', 'Singapur', 1.30, 103.79),
    ('NASA', 'UCLA_DiR1FfKNvjuUpBHmylQ', 'Vashington', 38.88, -77.03),
    ('ESA', 'UCIBaDdAbGlFDeS33shmlD0A', 'Parij', 48.85, 2.31),
    ('NVIDIA', 'UCHuiy8bXnmK5nisYHUd1J5g', 'Santa-Klara', 37.37, -121.96),
    ('Google for Developers', 'UC_x5XG1OV2P6uZZ5FSM9Ttw', 'Mauntin-Vyu', 37.42, -122.08),
    ('Microsoft Developer', 'UCsMica-v34Irf9KVTh6xx-g', 'Redmond', 47.64, -122.13),
    ('TecMundo', 'UCdmGjywrxeOPfC7vDllmSgQ', 'Kuritiba', -25.43, -49.27),
    ('TechCabal', 'UCfnyOJc7kgjZyxmvEafMQGQ', 'Lagos', 6.52, 3.37),
    ('Gadgets 360', 'UCx5e1u7BX0aKwEj3sdYXdXg', 'Yangi Dehli', 28.61, 77.21),
    ('Hardware Unboxed', 'UCI8iQa1hv7oV_Z8D35vVuSg', 'Melburn', -37.81, 144.96),
)
TECH_TITLE = re.compile(
    r'\b(?:ai|technology|tech|robot\w*|automat\w*|digital|chip\w*|data cent(?:er|re)s?|'
    r'semiconductor\w*|satellite\w*|quantum|software|electric vehicles?|iphone|android|'
    r'smartphones?|apple|google|samsung|microsoft|nvidia|meta|networks?|internet|streaming|'
    r'consoles?|telescopes?|startups?|cyber\w*)\b', re.I
)
LIVE_PAGES = {
    'dw-live': 'https://www.youtube.com/@dwnews/live',
    'france24-live': 'https://www.youtube.com/@France24_en/live',
    'aljazeera-live': 'https://www.aljazeera.com/live',
    'nasa-iss': 'https://esrs.jsc.nasa.gov/ESRS/HDEV/',
}
NATURAL_TYPES = {'wildfires': 'Yong‘in', 'severeStorms': 'Kuchli bo‘ron',
                 'volcanoes': 'Vulqon', 'floods': 'Suv toshqini', 'seaLakeIce': 'Muz',
                 'dustHaze': 'Chang bo‘roni', 'landslides': 'Ko‘chki'}
ALERT_TYPES = {'FL': 'Suv toshqini', 'TC': 'Tropik siklon', 'VO': 'Vulqon',
               'WF': 'Yong‘in', 'DR': 'Qurg‘oqchilik', 'TS': 'Sunami'}
GDACS = '{http://www.gdacs.org}'


def read(url, limit):
    with request(url) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('Feed too large')
    return raw


def video_signals(raw, channel, now):
    source, channel_id, city, lat, lon = channel
    root = ElementTree.fromstring(raw)
    if root.tag != ATOM + 'feed' or root.findtext(YOUTUBE + 'channelId') not in (channel_id, channel_id[2:]):
        raise ValueError('Unexpected YouTube feed')
    cutoff = now - timedelta(hours=72)
    for entry in root.findall(ATOM + 'entry'):
        if entry.findtext(YOUTUBE + 'channelId') != channel_id:
            continue
        code = entry.findtext(YOUTUBE + 'videoId', '')
        title = entry.findtext(ATOM + 'title', '').strip()
        if not re.fullmatch(VIDEO_ID, code) or not title:
            continue
        try:
            at = datetime.fromisoformat(entry.findtext(ATOM + 'published', ''))
        except ValueError:
            continue
        if at.tzinfo is None or not cutoff <= at <= now:
            continue
        group = entry.find(MEDIA + 'group')
        detail = group.findtext(MEDIA + 'description', '')[:700] if group is not None else ''
        if source in ('CNA Insider', 'The Verge') and not TECH_TITLE.search(title):
            continue
        stats = group.find(MEDIA + 'community/' + MEDIA + 'statistics') if group is not None else None
        views = stats.get('views', '') if stats is not None else ''
        # Upcoming premieres can appear in Atom before the public recording exists.
        if views == '0':
            continue
        yield dict(id='tech:' + code, kind='broadcast', title=title, at=at.isoformat(), source=source,
                   topic='Texnologiya', place=city + ' · manba joylashuvi', lat=lat, lon=lon,
                   video_id=code, url='https://www.youtube.com/watch?v=' + code, detail=detail, recent=True,
                   views=int(views) if views.isascii() and views.isdecimal() else 0)


def channel_videos(channel):
    raw = read('https://www.youtube.com/feeds/videos.xml?channel_id=' + channel[1], 400_000)
    return sorted(video_signals(raw, channel, datetime.now(timezone.utc)),
                  key=lambda row: (row['views'], row['at']), reverse=True)[:2]


def current_video(channel, url):
    page = read(url, 5_000_000).decode('utf-8', errors='replace')
    if channel in ('nasa-iss', 'aljazeera-live'):
        match = re.search(r'youtube(?:-nocookie)?\.com/embed/(' + VIDEO_ID + r')\b', page)
    else:
        if not re.search(r'"isLiveNow"\s*:\s*true', page):
            return ''
        match = re.search(r'rel="canonical" href="https://www\.youtube\.com/watch\?v=(' + VIDEO_ID + r')"', page)
    return match[1] if match else ''


def position(coords):
    lon, lat, *_ = coords
    if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError('Invalid coordinates')
    return {'lat': lat, 'lon': lon}


def earthquake_signals(data, now):
    rows = []
    for feature in data['features']:
        try:
            props = feature['properties']
            at = datetime.fromtimestamp(props['time'] / 1000, timezone.utc)
            if not now - timedelta(hours=72) <= at <= now:
                continue
            lon, lat, depth = feature['geometry']['coordinates']
            code = feature['id']
            if not re.fullmatch(r'[A-Za-z0-9_-]+', code):
                continue
            rows.append(dict(id='usgs:' + code, kind='earthquake', title=f"M{props['mag']:g} · {props['place'] or 'Zilzila'}",
                             topic='Zilzila', at=at.isoformat(), place=props['place'], source='USGS',
                             detail=f'Chuqurlik {depth:g} km', magnitude=props['mag'],
                             url=f'https://earthquake.usgs.gov/earthquakes/eventpage/{code}', **position((lon, lat))))
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue
    return sorted(rows, key=lambda row: (row['magnitude'], row['at']), reverse=True)[:36]


def earthquakes():
    data = fetch('https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson')
    return earthquake_signals(data, datetime.now(timezone.utc))


def natural_events():
    data = fetch('https://eonet.gsfc.nasa.gov/api/v3/events?status=open&category=wildfires,severeStorms,volcanoes,floods,seaLakeIce,dustHaze,landslides&limit=75')
    now = datetime.now(timezone.utc)
    by_category = {}
    for event in data['events']:
        code = event['id']
        if not re.fullmatch(r'EONET_\d+', code):
            continue
        category = event['categories'][0]['id']
        topic = NATURAL_TYPES.get(category, 'Tabiiy hodisa')
        for geometry in sorted(event['geometry'], key=lambda row: row['date'], reverse=True):
            try:
                at = datetime.fromisoformat(geometry['date'])
                if not now - timedelta(days=14) <= at <= now:
                    continue
                coords = geometry['coordinates']
                if geometry['type'] == 'Polygon':
                    coords = coords[0][0]
                geo = position(coords)
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            by_category.setdefault(category, []).append(dict(
                id='eonet:' + code, kind='natural', title=event['title'], topic=topic, at=at.isoformat(),
                source='NASA EONET', detail=event.get('description') or topic,
                url=f'https://eonet.gsfc.nasa.gov/api/v3/events/{code}', **geo))
            break
    return [row for rows in by_category.values() for row in sorted(rows, key=lambda row: row['at'], reverse=True)[:10]]


def disaster_signals(raw, now):
    root = ElementTree.fromstring(raw)
    if root.tag != 'rss' or root.find('channel') is None:
        raise ValueError('Unexpected GDACS feed')
    for item in root.findall('./channel/item'):
        group = item.findtext(GDACS + 'eventtype')
        if group not in ALERT_TYPES or item.findtext(GDACS + 'alertlevel') not in ('Orange', 'Red'):
            continue
        try:
            at = parsedate_to_datetime(item.findtext('pubDate', ''))
            if not now - timedelta(days=7) <= at <= now:
                continue
            lat, lon = map(float, item.findtext('{http://www.georss.org/georss}point', '').split())
            url = urlsplit(item.findtext('link', ''))
            if url.hostname != 'www.gdacs.org' or url.path != '/report.aspx':
                continue
            yield dict(id='gdacs:' + item.findtext('guid', ''), kind='disaster', title=item.findtext('title'),
                       topic=ALERT_TYPES[group], detail=item.findtext('description', ''), at=at.isoformat(),
                       source='Global Disaster Alert and Coordination System, GDACS',
                       url=url._replace(scheme='https').geturl(), **position((lon, lat)))
        except (TypeError, ValueError):
            continue


def disaster_alerts():
    raw = read('https://www.gdacs.org/xml/rss_7d.xml', 2_000_000)
    rows = sorted(disaster_signals(raw, datetime.now(timezone.utc)), key=lambda row: row['at'], reverse=True)
    unique = {}
    for row in rows:
        unique.setdefault(row['id'], row)
    return list(unique.values())[:24]
