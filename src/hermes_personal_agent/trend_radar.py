"""Public and opt-in trend sources for the desktop Global kuzatuv panel."""
import json
import os
import re
import threading
import time
import unicodedata
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode, urlsplit
from xml.etree import ElementTree as ET

import httpx

from .hud_signals import FEEDS, news_today, news_window, plain, rss_time


COUNTRIES = {
    'UZ': 'O‘zbekiston', 'KZ': 'Qozog‘iston', 'KG': 'Qirg‘iziston', 'TM': 'Turkmaniston',
    'US': 'AQSH', 'GB': 'Buyuk Britaniya', 'DE': 'Germaniya', 'FR': 'Fransiya', 'IT': 'Italiya',
    'ES': 'Ispaniya', 'TR': 'Turkiya', 'RU': 'Rossiya', 'IN': 'Hindiston', 'PK': 'Pokiston',
    'JP': 'Yaponiya', 'KR': 'Janubiy Koreya', 'ID': 'Indoneziya', 'PH': 'Filippin', 'VN': 'Vyetnam',
    'BR': 'Braziliya', 'AR': 'Argentina', 'MX': 'Meksika', 'CA': 'Kanada', 'AU': 'Avstraliya',
    'ZA': 'Janubiy Afrika', 'NG': 'Nigeriya', 'EG': 'Misr', 'AE': 'BAA', 'SA': 'Saudiya Arabistoni',
}
WORLD_SAMPLE = ('US', 'GB', 'TR', 'IN', 'JP', 'BR', 'ZA', 'AU')
NEWS = {
    'UZ': (*[FEEDS[k] for k in ('kun', 'gazeta')],
           ('Daryo', 'https://daryo.uz/rss/'), ('Spot', 'https://www.spot.uz/oz/rss/')),
    'world': (('BBC World', 'https://feeds.bbci.co.uk/news/world/rss.xml'),
              ('Al Jazeera', 'https://www.aljazeera.com/xml/rss/all.xml')),
}
TELEGRAM = {'UZ': 'https://uz.search-t.me/trending', 'world': 'https://en.search-t.me/trending'}
EXTERNAL = (
    ('tiktok', 'TikTok Creative Center', 'Hashtag va video trendlari', 'https://ads.tiktok.com/creative/creativeCenter/trends?LanguageId=1'),
    ('instagram', 'Instagram · Spytrend', 'Oxirgi 7 kunning Reels reytingi', 'https://spytrend.com/top-viral-videos'),
    ('youtube', 'YouTube · Trends24', 'Dunyo bo‘yicha videolar va Shorts', 'https://youtube.trends24.in/'),
    ('x', 'X · Trends24', 'Dunyo va mavjud hududlar', 'https://trends24.in/'),
    ('telegram', 'Telegram · TGStat', 'O‘zbekiston bo‘yicha ochiq postlar reytingi', 'https://uz.tgstat.com/ratings/posts'),
)
OUTLET_HOSTS = {
    'Kun.uz': {'kun.uz', 'www.kun.uz'}, 'Gazeta.uz': {'gazeta.uz', 'www.gazeta.uz'},
    'Daryo': {'daryo.uz', 'www.daryo.uz'}, 'Spot': {'spot.uz', 'www.spot.uz'},
    'BBC World': {'bbc.com', 'www.bbc.com', 'bbc.co.uk', 'www.bbc.co.uk'},
    'Al Jazeera': {'aljazeera.com', 'www.aljazeera.com'},
}
PUBLIC_HOSTS = {'www.google.com', 'trends.google.com', 't.me', 'www.youtube.com', 'x.com', 'www.tiktok.com',
                *(urlsplit(url).hostname for url in TELEGRAM.values()),
                *(urlsplit(url).hostname for outlets in NEWS.values() for _, url in outlets),
                *(urlsplit(row[3]).hostname for row in EXTERNAL), *set.union(*OUTLET_HOSTS.values())}
BRANDS = {'search': 'Google Trends', 'telegram': 'Telegram · Search-t.me', 'news': 'OAV sarlavhalari',
          'youtube': 'YouTube Data API', 'x': 'X', 'tiktok': 'TikTok · Hashtaglar'}
YT_TOKEN = 'HPA_TRENDS_YOUTUBE_API_KEY'
X_TOKEN = 'HPA_TRENDS_X_BEARER_TOKEN'
TIKTOK_TOKEN = 'HPA_TRENDS_TIKTOK_ACCESS_TOKEN'
TIKTOK_ACCOUNT = 'HPA_TRENDS_TIKTOK_ADVERTISER_ID'
TIKTOK_MARKETS = frozenset('US GB DE FR IT ES TR JP KR ID PH VN BR AR MX CA AU ZA EG AE SA'.split())
SOURCE_TIMEOUT = 7
LAST_GOOD_SECONDS = 6 * 3600


def allowed_link(url):
    try:
        parts = urlsplit(url)
        return (parts.scheme == 'https' and parts.hostname in PUBLIC_HOSTS and parts.username is None
                and parts.port in (None, 443) and len(url) <= 2048)
    except (TypeError, ValueError):
        return False


def request_bytes(url, *, params=None, headers=None):
    with httpx.stream('GET', url, params=params,
                      headers={'User-Agent': 'Yordamchi-TrendRadar/1.0', **(headers or {})},
                      timeout=SOURCE_TIMEOUT, follow_redirects=headers is None) as response:
        response.raise_for_status()
        payload = bytearray()
        for chunk in response.iter_bytes(chunk_size=16384):
            payload.extend(chunk)
            if len(payload) > 2_000_000:
                raise ValueError('Trend source exceeds size limit')
        return bytes(payload)


def rss_rows(raw):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        raise ValueError('XML declarations are unsupported')
    root = ET.fromstring(raw)
    if root.tag.rsplit('}', 1)[-1] not in ('rss', 'feed', 'RDF'):
        raise ValueError('Expected RSS or Atom')
    for item in root.iter():
        if item.tag.rsplit('}', 1)[-1] not in ('item', 'entry'):
            continue
        fields = {node.tag.rsplit('}', 1)[-1]: node for node in item}
        stamp = next((fields[key].text for key in ('pubDate', 'published', 'updated', 'date') if key in fields), '')
        link = fields.get('link')
        yield dict(title=plain(fields['title'].text)[:300] if 'title' in fields else '',
                   at=rss_time(stamp), metric=plain(fields['approx_traffic'].text)[:35] if 'approx_traffic' in fields else '',
                   url=(link.text or link.get('href', '')).strip() if link is not None else '')


def recent(at, hours):
    return bool(at and datetime.now(timezone.utc) - timedelta(hours=hours)
                <= datetime.fromisoformat(at) <= datetime.now(timezone.utc) + timedelta(hours=2))


def search_rows(region, raw):
    return [dict(row, url='https://www.google.com/search?' + urlencode({'q': row['title'], 'gl': region}),
                 metric=(row['metric'] + ' qidiruv') if row['metric'] else '', market=region)
            for row in rss_rows(raw) if row['title'] and recent(row['at'], 48)]


def news_rows(name, raw):
    window = news_window()
    rows = [dict(row, publisher=name) for row in rss_rows(raw)
            if row['title'] and news_today(row['at'], window) and allowed_link(row['url'])
            and urlsplit(row['url']).hostname in OUTLET_HOSTS[name]]
    return rows[:18]


JSON_LD = re.compile(rb'<script\s+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)


def telegram_rows(raw):
    for match in JSON_LD.finditer(raw):
        obj = json.loads(match[1])
        if not isinstance(obj, dict) or obj.get('@type') != 'ItemList':
            continue
        rows = []
        for item in obj.get('itemListElement', [])[:30]:
            handle = re.search(r'/channel/([A-Za-z0-9_]+)/?$', urlsplit(item.get('url', '')).path)
            title = plain(item.get('name', ''))[:180]
            if handle and title:
                rows.append(dict(title=title, url='https://t.me/' + handle[1], metric='@' + handle[1]))
        return rows
    raise ValueError('Telegram channel chart missing')


def youtube_rows(region, token):
    raw = request_bytes('https://www.googleapis.com/youtube/v3/videos',
                        params={'part': 'snippet,statistics', 'chart': 'mostPopular',
                                'regionCode': region, 'maxResults': 20, 'key': token},
                        headers={'Accept': 'application/json'})
    rows = []
    for item in json.loads(raw)['items']:
        video = item.get('id', '')
        snippet = item.get('snippet', {})
        title = plain(snippet.get('title'))[:180]
        if title and re.fullmatch(r'[A-Za-z0-9_-]{11}', video):
            views = str(item.get('statistics', {}).get('viewCount', ''))
            rows.append(dict(title=title, url='https://www.youtube.com/watch?v=' + video,
                             metric=(views + ' ko‘rish') if views.isdecimal() else '',
                             publisher=plain(snippet.get('channelTitle'))[:90], at=rss_time(snippet.get('publishedAt'))))
    return rows


def x_rows(token):
    raw = request_bytes('https://api.x.com/2/trends/by/woeid/1',
                        params={'max_trends': 20, 'trend.fields': 'trend_name,tweet_count'},
                        headers={'Authorization': 'Bearer ' + token})
    rows = []
    for item in json.loads(raw)['data']:
        title = plain(item.get('trend_name'))[:180]
        count = item.get('tweet_count')
        if title:
            rows.append(dict(title=title, url='https://x.com/search?' + urlencode({'q': title}),
                             metric=f'{count} post / 24 soat' if isinstance(count, int) else ''))
    return rows


def tiktok_rows(region, token, account):
    raw = request_bytes('https://business-api.tiktok.com/open_api/v1.3/discovery/trending_list/',
                        params={'advertiser_id': account, 'discovery_type': 'HASHTAG',
                                'country_code': region, 'date_range': '7DAY'},
                        headers={'Access-Token': token})
    response = json.loads(raw)
    if response.get('code') != 0:
        raise ValueError('TikTok discovery request failed')
    rows = []
    for item in response['data']['list'][:25]:
        name = plain(item.get('hashtag_name')).lstrip('#')[:120]
        if name:
            rows.append(dict(title='#' + name, url='https://www.tiktok.com/tag/' + quote(name, safe=''),
                             publisher=COUNTRIES[region]))
    return rows


def topic_key(text):
    return ' '.join(re.findall(r'\w+', unicodedata.normalize('NFKC', text.casefold())))


def search_overview(results):
    topics = {}
    for result in results:
        for row in result['rows']:
            key = topic_key(row['title'])
            if not key:
                continue
            topic = topics.setdefault(key, dict(row, markets=[]))
            if row['market'] not in topic['markets']:
                topic['markets'].append(row['market'])
            topic['at'] = max(topic['at'], row['at'])
    ordered = sorted(topics.values(), key=lambda row: (len(row['markets']), row['at']), reverse=True)
    return [dict(row, metric='', publisher=', '.join(COUNTRIES[code] for code in row['markets']),
                 **{'note': f'{len(row["markets"])} mamlakatda' if len(row['markets']) > 1 else ''})
            for row in ordered]


@dataclass(frozen=True)
class Source:
    key: str
    label: str
    fetch: Callable[[], list]
    private_api: bool = False
    url: str = ''


class TrendRadar:
    def __init__(self):
        self.cache = {}
        self.lock = threading.Lock()

    @staticmethod
    def sources(geo):
        codes = WORLD_SAMPLE if geo == 'world' else (geo,)
        jobs = [('search', Source('google-' + code, 'Google Trends · ' + COUNTRIES[code],
                                  lambda g=code: search_rows(g, request_bytes(
                                      'https://trends.google.com/trending/rss', params={'geo': g})),
                                  url='https://trends.google.com/trending?geo=' + code)) for code in codes]
        jobs.extend(('news', Source('news-' + name, name, lambda n=name, u=url: news_rows(n, request_bytes(u)), url=url))
                    for name, url in NEWS.get(geo, ()))
        if geo in TELEGRAM:
            label = 'Search-t.me · o‘zbekcha' if geo == 'UZ' else 'Search-t.me · inglizcha'
            jobs.append(('telegram', Source('tg-' + geo, label, lambda: telegram_rows(request_bytes(TELEGRAM[geo])),
                                            url=TELEGRAM[geo])))
        if geo != 'world' and (key := os.environ.get(YT_TOKEN)):
            jobs.append(('youtube', Source('youtube-' + geo, 'YouTube Data API', lambda: youtube_rows(geo, key), True)))
        if geo == 'world' and (token := os.environ.get(X_TOKEN)):
            jobs.append(('x', Source('x-world', 'X', lambda: x_rows(token), True)))
        tiktok_market = 'US' if geo == 'world' else geo
        tiktok_token, account = os.environ.get(TIKTOK_TOKEN), os.environ.get(TIKTOK_ACCOUNT)
        if tiktok_market in TIKTOK_MARKETS and tiktok_token and account:
            jobs.append(('tiktok', Source('tiktok-' + tiktok_market, 'TikTok · ' + COUNTRIES[tiktok_market],
                                          lambda: tiktok_rows(tiktok_market, tiktok_token, account), True)))
        return jobs

    def fetch(self, source, force):
        now = time.monotonic()
        cached = self.cache.get(source.key)
        wait = 1200 if source.private_api else 60 if force or (cached and cached['error']) else 300
        if cached and now - cached['checked'] < wait:
            return cached
        try:
            rows = source.fetch()
            record = dict(rows=rows, at=datetime.now(timezone.utc).isoformat(), saved=now, error=False)
        except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError, ET.ParseError):
            previous = cached if cached and now - cached['saved'] < LAST_GOOD_SECONDS else None
            record = dict(previous or dict(rows=[], at='', saved=0), error=True)
        record.update(checked=now, label=source.label, url=source.url)
        self.cache[source.key] = record
        return record

    def snapshot(self, scope='both', force=False):
        if scope not in ('both', 'world', *COUNTRIES):
            raise ValueError('Trend hududini tanlang.')
        geos = ('UZ', 'world') if scope == 'both' else (scope,)
        jobs = {geo: self.sources(geo) for geo in geos}
        with self.lock, ThreadPoolExecutor(max_workers=12) as workers:
            pending = {source.key: workers.submit(self.fetch, source, force)
                       for jobs_for_geo in jobs.values() for _, source in jobs_for_geo}
            sections = []
            for geo in geos:
                groups = {}
                for kind, source in jobs[geo]:
                    groups.setdefault(kind, []).append(pending[source.key].result())
                items = []
                for kind in BRANDS:
                    results = groups.get(kind)
                    if not results:
                        continue
                    rows = [row for result in results for row in result['rows']]
                    label = BRANDS[kind]
                    detail = ''
                    if kind == 'search' and geo == 'world':
                        rows = search_overview(results)
                        detail = (f'{sum(bool(result["at"]) and not result["error"] for result in results)}'
                                  f' / {len(WORLD_SAMPLE)} mamlakat oqimi')
                    if kind == 'telegram':
                        detail = '7 kunlik obunachi o‘sishi · ' + ('o‘zbekcha katalog' if geo == 'UZ' else 'inglizcha katalog')
                    if kind == 'tiktok':
                        detail = '7 kun · ' + COUNTRIES['US' if geo == 'world' else geo]
                    if kind == 'news':
                        window = news_window()
                        rows = [row for row in rows if news_today(row.get('at'), window)]
                        headlines = {}
                        for row in sorted(rows, key=lambda row: row['at'], reverse=True):
                            headlines.setdefault(topic_key(row['title']), row)
                        rows = list(headlines.values())
                        detail = 'Bugun · Toshkent vaqti'
                    items.append(dict(kind=kind, label=label, detail=detail, rows=rows,
                                      sources=[{key: result[key] for key in ('label', 'at', 'error', 'url')} for result in results]))
                sections.append(dict(geo=geo, label='Dunyo' if geo == 'world' else COUNTRIES[geo], groups=items))
            return {'regions': list(COUNTRIES.items()), 'sections': sections, 'links': EXTERNAL}
