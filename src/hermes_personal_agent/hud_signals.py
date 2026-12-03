"""Local HUD signals, provenance and opt-in map position."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from filelock import FileLock
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from .database import connect
from .documents import TextHTML
from .knowledge import Knowledge, normalize, scrub, timestamp
from .voice_common import STATE

FEEDS = {
    'kun': ('Kun.uz', 'https://kun.uz/news/rss'),
    'gazeta': ('Gazeta.uz', 'https://www.gazeta.uz/oz/rss/'),
    'president': ('Prezident matbuot xizmati', 'https://president.uz/oz/lists/news'),
    'bbc': ('BBC Politics', 'https://feeds.bbci.co.uk/news/politics/rss.xml'),
    'pbs': ('PBS NewsHour · Siyosat', 'https://www.pbs.org/newshour/feeds/rss/politics'),
    'tass': ('TASS', 'https://tass.com/rss/v2.xml'),
    'un': ('UN News', 'https://news.un.org/feed/subscribe/en/news/all/rss.xml'),
}
PLACES = {
    'toshkent': ('Toshkent',41.31,69.28), 'samarqand': ('Samarqand',39.65,66.96),
    'o‘zbekiston': ('O‘zbekiston',41.31,69.28), 'qozog‘iston': ('Qozog‘iston',51.16,71.43),
    'qirg‘iziston': ('Qirg‘iziston',42.87,74.60), 'tojikiston': ('Tojikiston',38.56,68.79),
    'turkmaniston': ('Turkmaniston',37.96,58.33), 'afg‘oniston': ('Afg‘oniston',34.56,69.21),
    'ukraina': ('Ukraina',50.45,30.52), 'rossiya': ('Rossiya',55.75,37.62),
    'aqsh': ('AQSH',38.9,-77.04), 'eron': ('Eron',35.69,51.39), 'xitoy': ('Xitoy',39.90,116.41),
    'ukraine': ('Ukraina', 49, 31), 'kyiv': ('Kyiv', 50.45, 30.52),
    'gaza': ('G‘azo', 31.5, 34.45), 'sudan': ('Sudan', 15.6, 32.5),
    'haiti': ('Gaiti', 19, -72.4), 'afghanistan': ('Afg‘oniston', 34.5, 69.2),
    'myanmar': ('Myanma', 19.75, 96.1), 'uzbekistan': ('O‘zbekiston', 41.3, 69.25),
    'lebanon': ('Livan', 33.9, 35.5), 'somalia': ('Somali', 2.05, 45.3),
    'syria': ('Suriya', 33.5, 36.3), 'yemen': ('Yaman', 15.4, 44.2),
    'venezuela': ('Venesuela', 10.5, -66.9), 'pakistan': ('Pokiston', 30, 70),
    'india': ('Hindiston', 22.5, 79), 'indian': ('Hindiston', 22.5, 79),
    'taiwan': ('Tayvan', 23.7, 121), 'malaysia': ('Malayziya', 4.2, 102),
    'japan': ('Yaponiya', 36.2, 138), 'china': ('Xitoy', 36, 104),
    'south korea': ('Janubiy Koreya', 36.4, 127.8), 'brazil': ('Braziliya', -10, -54),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, at TEXT NOT NULL, payload TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS signals_at ON signals(kind, at DESC);
CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, payload TEXT NOT NULL);
"""


def plain(text):
    parser = TextHTML()
    parser.feed(text or '')
    return scrub(' '.join(' '.join(parser.text).split()))


def https(value):
    return value if value and urlsplit(value).scheme == 'https' and urlsplit(value).hostname else ''


def matched_topics(text, topics):
    text = normalize(text)
    return [term for term in topics
            if (key := normalize(term).strip()) and re.search(r'(?<!\w)' + re.escape(key) + r'(?!\w)', text)]


TASHKENT = ZoneInfo('Asia/Tashkent')
NEWS_INTERVAL = 600


def news_window():
    now = datetime.now(timezone.utc)
    midnight = now.astimezone(TASHKENT).replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(timezone.utc), now


def news_today(stamp, window):
    try:
        published = datetime.fromisoformat(stamp)
        return published.tzinfo is not None and window[0] <= published <= window[1]
    except (TypeError, ValueError):
        return False


def rss_time(value):
    try:
        return parsedate_to_datetime(value).astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError):
        try:
            return datetime.fromisoformat(value).astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError):
            return ''


POLITICAL_TERMS = re.compile(
    r"\b(?:prezident|president|siyosat|politic|senat|kongress|congress|parlament|parliament|diplomat|"
    r"election|saylov|elchi|ambassador|minister|vazir|hukumat|government|governor|gubernator|"
    r"legislat|lawmakers?|treaty|deputat|kengash|qonun|summit|sammit|sanksiya|sanction|"
    r"ceasefire|muzokara|negotiat|sulh|referendum|koalitsiya|coalition|white house|oq uy|"
    r"kremlin|kreml|defence|defense|security council|xavfsizlik kengashi|united nations|"
    r"nato|bmt|mirziyoyev|trump|tramp|putin|zelensk|starmer|legislatur)",re.I)
ENTERTAINMENT = re.compile(
    r"\b(?:kinofilm|serial(?:lar)?|teleserial|film premiere|kino premyera|soap opera|sitcom|"
    r"box office|hollywood|movie review|futbol|football|tennis|showbiz|shou-biznes)",re.I)


def political_story(key,title,detail,category):
    if ENTERTAINMENT.search(title+' '+category):
        return False
    if key in ('bbc','pbs'):
        return True
    return bool(POLITICAL_TERMS.search(title+' '+category) or
                POLITICAL_TERMS.search(detail[:260]))


def feed_signals(key, raw):
    source, _ = FEEDS[key]
    if key == 'president':
        page=raw.decode('utf-8')
        pattern=r'<a href="(/oz/lists/view/\d+)"[^>]*>\s*(.*?)\s*</a>\s*</span>\s*<div[^>]*>\s*<span class="date_text">(\d{2}-\d{2}-\d{4})</span>'
        for path,markup,day in re.findall(pattern,page,re.S):
            title=plain(markup)
            if not title:continue
            url='https://president.uz'+path
            yield dict(id=key+':'+url,kind='news',political=True,title=title,detail=title,source=source,topic='Prezident faoliyati',
                       date_only=True,at=datetime.strptime(day,'%d-%m-%Y').replace(tzinfo=TASHKENT).astimezone(timezone.utc).isoformat(),
                       url=url,language='uz',lat=41.31,lon=69.28,place='Toshkent · matbuot xizmati')
        return
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        raise ValueError('XML declarations are unsupported')
    root = ElementTree.fromstring(raw)
    items = [item for item in root.iter() if item.tag.split('}')[-1] in ('item', 'entry')]
    for item in items[:30]:
        fields = {field.tag.split('}')[-1]: field for field in item}
        def value(*names):
            return next((fields[name].text for name in names if name in fields and fields[name].text), '')
        title = plain(value('title'))
        link = https(value('link') or (fields['link'].get('href') if 'link' in fields else ''))
        at = rss_time(value('pubDate', 'date', 'updated', 'published'))
        if not title or not link or not at:
            continue
        detail = plain(value('description', 'summary', 'content'))[:1800]
        local = key in ('kun','gazeta')
        if key == 'kun':
            alphabet = str.maketrans({'ö':'o‘','ğ':'g‘','ş':'sh','ç':'ch','Ö':'O‘','Ş':'Sh','Ç':'Ch'})
            title, detail = title.translate(alphabet), detail.translate(alphabet)
        categories=' '.join(str(child.text or '') for child in item if child.tag.split('}')[-1]=='category')
        political = political_story(key,title,detail,categories)
        domestic = local and not ENTERTAINMENT.search(title+' '+categories)
        if not political and not domestic:
            continue
        fallback = {
            'kun':('Toshkent',41.31,69.28),'gazeta':('Toshkent',41.31,69.28),
            'bbc':('London',51.50,-.12),'pbs':('Vashington',38.90,-77.04),
            'tass':('Moskva',55.75,37.62),'un':('Nyu-York',40.75,-73.97),
        }
        label,lat,lon=fallback[key]
        geo=dict(lat=lat,lon=lon,place=label+' · tahririyat')
        if place := next((PLACES[name] for name in PLACES if re.search(r'\b'+re.escape(name),title,re.I)),None):
            label,lat,lon=place
            geo=dict(lat=lat,lon=lon,place=label+' · mavzu')
        topic='Siyosat' if political else (categories[:60] or 'O‘zbekiston yangiliklari')
        image = ''
        if key in ('un','gazeta') and 'enclosure' in fields:
            enclosure = fields['enclosure']
            candidate = https(enclosure.get('url'))
            if (candidate and enclosure.get('type', '').startswith('image/')
                    and urlsplit(candidate).hostname in ('global.unitednations.entermediadb.net','www.gazeta.uz')):
                image = candidate
        yield dict(id=key + ':' + link, kind='news', title=title, detail=detail, source=source,
                   political=political, regional=domestic, topic=topic, at=at, url=link, priority=False, image_url=image, language='uz' if local else 'en', **geo)


def read_feed(key):
    source, url = FEEDS[key]
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; Yordamchi-HUD/1.0)',
                                   'Accept': 'application/json, application/rss+xml, application/xml'})
    with urlopen(request, timeout=6) as response:
        if response.headers.get('Content-Encoding','').lower()=='gzip':
            import gzip
            with gzip.GzipFile(fileobj=response) as opened:
                raw=opened.read(2_000_001)
        else:
            raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError('Feed exceeds size limit')
    window = news_window()
    items = [row for row in feed_signals(key, raw) if news_today(row["at"], window)]
    if key in ('kun','gazeta'):
        from .hud_stories import POLITICS, article_media
        candidates=[r for r in items if POLITICS.search(r['title']+' '+r['detail']) or 'video' in r['topic'].lower()][:6]
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs=[(r,pool.submit(article_media,r['url'])) for r in candidates]
            for row,job in jobs:
                try:
                    row.update(job.result())
                except (OSError, ValueError):
                    pass
    return source, items


class Signals:
    def __init__(self, path=None):
        self.path = path or STATE / 'hud.sqlite3'
        with connect(self.path) as db:
            db.executescript(SCHEMA)

    def add(self, *items):
        with connect(self.path) as db:
            window = news_window()
            for item in items:
                if item['kind'] == 'news' and not news_today(item.get('at'), window):
                    continue
                db.execute('INSERT OR REPLACE INTO signals VALUES (?,?,?,?)',
                           (item['id'], item['kind'], item['at'], json.dumps(item, ensure_ascii=False)))
            db.execute("DELETE FROM signals WHERE id NOT IN (SELECT id FROM signals WHERE kind='telegram' ORDER BY at DESC LIMIT 250) "
                       "AND id NOT IN (SELECT id FROM signals WHERE kind='news' ORDER BY at DESC LIMIT 250)")

    def get(self, key, default=None):
        with connect(self.path) as db:
            row = db.execute('SELECT payload FROM preferences WHERE key=?', (key,)).fetchone()
        return json.loads(row['payload']) if row else default

    def set(self, key, value):
        with connect(self.path) as db:
            db.execute('INSERT OR REPLACE INTO preferences VALUES (?,?)', (key, json.dumps(value, ensure_ascii=False)))

    def place(self, args):
        if args.get('clear') is True:
            self.set('location', None)
            return None
        lat, lon = float(args['lat']), float(args['lon'])
        if not -90 <= lat <= 90 or not -180 <= lon <= 180:
            raise ValueError('Kenglik −90…90, uzunlik −180…180 oralig‘ida bo‘lsin.')
        value = {'lat': round(lat, 5), 'lon': round(lon, 5),
                 'label': str(args.get('label') or 'Mening joyim')[:60]}
        self.set('location', value)
        return value

    def topics(self, value):
        topics = list(dict.fromkeys(term.strip()[:40] for term in str(value).split(',') if term.strip()))[:15]
        self.set('topics', topics)
        return topics

    @staticmethod
    def expire_news(db):
        start, now = news_window()
        db.execute("DELETE FROM signals WHERE kind='news' AND "
                   "(julianday(at) IS NULL OR julianday(at) NOT BETWEEN julianday(?) AND julianday(?))",
                   (start.isoformat(), now.isoformat()))

    def refresh(self):
        started = timestamp()
        with connect(self.path) as db:
            self.expire_news(db)
        failures = []
        with ThreadPoolExecutor(max_workers=len(FEEDS)) as pool:
            futures = {key: pool.submit(read_feed, key) for key in FEEDS}
            for key, future in futures.items():
                try:
                    _, items = future.result()
                    self.add(*items)
                except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError):
                    failures.append(FEEDS[key][0])
        info = {'at': started, 'unavailable': failures}
        self.set('feeds', info)
        return info

    def refresh_if_due(self, interval=NEWS_INTERVAL):
        with FileLock(str(self.path) + '.feeds.lock', timeout=55):
            status = self.get('feeds', {})
            window = news_window()
            if news_today(status.get('at'), window):
                age = (window[1] - datetime.fromisoformat(status['at'])).total_seconds()
                if age < interval:
                    return status
            return self.refresh()

    def snapshot(self, refresh=False, include_graph=True):
        feed_status = self.refresh_if_due(25) if refresh else self.get('feeds', {})
        topics = self.get('topics', [])
        with connect(self.path) as db:
            self.expire_news(db)
            rows = db.execute('SELECT payload FROM signals ORDER BY at DESC LIMIT 600').fetchall()
        items = [json.loads(row['payload']) for row in rows]
        # Rows ingested by earlier versions may contain general-purpose news.
        legacy = {'TechCrunch','Federal Reserve','ECB','USGS',*(name for name,_ in FEEDS.values())}
        items=[r for r in items if r.get('kind')!='news' or r.get('political') or r.get('regional') or r.get('source') not in legacy]
        for item in items:
            if item['kind'] == 'news':
                haystack = ' '.join(item.get(k, '') or '' for k in ('title', 'detail', 'topic'))
                item['matches'] = matched_topics(haystack, topics)
        items.sort(key=lambda item: (item['kind'] == 'telegram', bool(item.get('matches'))), reverse=True)
        relations = Knowledge().list_relations() if include_graph else []
        # Reserve space for both regional reporting and international context.
        local = [row for row in items if row.get('language') == 'uz']
        other = [row for row in items if row.get('language') != 'uz']
        selected = [*local[:36], *other[:max(24,60-len(local))]]
        selected.extend(local[36:36+max(0,60-len(selected))])
        selected.sort(key=lambda row:(row['kind']=='telegram',bool(row.get('matches')),row.get('language')=='uz'),reverse=True)
        return {'location': self.get('location'), 'items': selected[:60],
                'topics': topics, 'feeds': feed_status, 'relations': relations}
