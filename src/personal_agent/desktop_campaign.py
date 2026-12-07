"""Optional publisher-managed announcements for the desktop."""
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

FEED = 'https://a01.uz/desktop-campaign.json'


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
    with urlopen(Request(FEED, headers={'User-Agent':'A01-Desktop'}), timeout=10) as response:
        return active(json.loads(response.read(8192)), datetime.now(timezone.utc))
