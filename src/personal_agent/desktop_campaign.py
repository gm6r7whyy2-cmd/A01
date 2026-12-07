"""Optional publisher-managed announcements for the desktop."""
import json
import platform
import re
import secrets
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from filelock import FileLock

from . import __version__
from .setup_wizard import private_json
from .voice_common import APP_HOME

FEED = 'https://a01.uz/desktop-campaign.json'
DISTRIBUTION = 'https://connect.a01.uz/desktop'
PREFERENCE = APP_HOME / 'installation-analytics.json'
PLATFORM = {'Windows': 'windows', 'Darwin': 'macos', 'Linux': 'linux'}.get(platform.system(), 'linux')


def active(data, now):
    if not isinstance(data, dict) or data.get('enabled') is not True:
        return None
    try:
        key = data['id']
        text = data['text'].strip()
        url = urlsplit(data['url'])
        start, end = (datetime.fromisoformat(data[name]) for name in ('starts_at', 'ends_at'))
        if (not re.fullmatch('[a-zA-Z0-9_-]{1,60}', key) or not 1 <= len(text) <= 180 or
                url.scheme != 'https' or not url.hostname or url.username or url.password or
                not start <= now < end):
            return None
        return {'id':key, 'text':text, 'url':url.geturl(), 'ends':end.timestamp()}
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def fetch():
    now = datetime.now(timezone.utc)
    query = urlencode({'platform': PLATFORM, 'version': __version__})
    try:
        with urlopen(Request(DISTRIBUTION + '/campaigns?' + query, headers={'User-Agent': 'A01-Desktop'}),
                     timeout=8) as response:
            data = json.loads(response.read(45000))
        rows = []
        for row in data['items']:
            end = int(row['ends'])
            if (row['kind'] not in ('message', 'ad') or not re.fullmatch(r'[a-f0-9]{32}', row['id'])
                    or not isinstance(row['title'], str) or not 1 <= len(row['title']) <= 90
                    or not isinstance(row['text'], str) or not 1 <= len(row['text']) <= 280
                    or end <= now.timestamp()):
                continue
            if row['url']:
                url = urlsplit(row['url'])
                if url.scheme != 'https' or not url.hostname or url.username is not None or url.password is not None:
                    continue
            rows.append({key: row[key] for key in ('id', 'kind', 'title', 'text', 'url')} | {'ends': end})
        return rows
    except (URLError, OSError, TypeError, ValueError, KeyError):
        with urlopen(Request(FEED, headers={'User-Agent': 'A01-Desktop'}), timeout=8) as response:
            item = active(json.loads(response.read(8192)), now)
        return [dict(item, kind='ad', title='Reklama')] if item else []


def preference():
    try:
        return json.loads(PREFERENCE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def analytics_setting():
    return {'enabled': preference().get('enabled') is True}


def configure_analytics(enabled):
    with FileLock(str(PREFERENCE) + '.lock', timeout=8):
        record = preference()
        key = record.get('key')
        if enabled or key:
            private_json(PREFERENCE, {'enabled': enabled, 'key': key or secrets.token_hex(32)})
    return analytics_setting()


def report_installation():
    with FileLock(str(PREFERENCE) + '.lock', timeout=8):
        record = preference()
        key = record.get('key')
        if not isinstance(key, str) or not re.fullmatch(r'[a-f0-9]{64}', key):
            return
        enabled = record.get('enabled') is True
        payload = {'key': key, 'platform': PLATFORM, 'version': __version__} if enabled else {
            'key': key, 'withdraw': True}
        request = Request(DISTRIBUTION + '/installation', data=json.dumps(payload).encode(),
                          headers={'Content-Type': 'application/json', 'User-Agent': 'A01-Desktop'})
        with urlopen(request, timeout=6) as response:
            if response.status == 200 and not enabled:
                PREFERENCE.unlink(missing_ok=True)
