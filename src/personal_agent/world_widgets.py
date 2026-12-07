"""User-managed World dashboard sources and read-only refresh."""
import asyncio
import ipaddress
import json
import re
import time
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlsplit
from uuid import uuid4
from xml.etree import ElementTree

import aiohttp
from aiohttp.resolver import ThreadedResolver
from filelock import FileLock

from .setup_wizard import private_json
from .voice_common import STATE

TYPES = {'link', 'embed', 'web', 'feed', 'json', 'instagram'}
BUILT_INS = {'news', 'world'}
INTERVALS = (60, 300, 900, 3600)
STORE = STATE / 'world-widgets.json'
MAX_SOURCE = 512 * 1024


def https(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 2048 or any(c.isspace() or c == '\\' for c in value):
        raise ValueError('HTTPS manzilini tekshiring.')
    try:
        url = urlsplit(value)
        if (url.scheme != 'https' or '.' not in (url.hostname or '') or url.port not in (443, None)
                or url.username is not None or url.password is not None
                or any(key.casefold() in ('access_token', 'token', 'api_key', 'password', 'secret')
                       for key, _ in parse_qsl(url.query.replace(';', '&'), keep_blank_values=True, max_num_fields=30))):
            raise ValueError
    except ValueError:
        raise ValueError('Ochiq HTTPS manzilini kiriting. Maxfiy kalit yoki parolni URL’ga qo‘ymang.') from None
    return value


def load():
    try:
        raw = json.loads(STORE.read_text(encoding='utf-8'))
    except FileNotFoundError:
        raw = {}
    return {'widgets': raw.get('widgets', []), 'hidden': raw.get('hidden', [])}


def widget(data, key):
    kind = data.get('kind')
    title = str(data.get('title', '')).strip()
    size = data.get('size', 'medium')
    interval = data.get('interval', 300)
    if (kind not in TYPES or not 1 <= len(title) <= 90 or size not in ('medium', 'wide')
            or type(interval) is not int or interval not in INTERVALS):
        raise ValueError('Vidjet turi, nomi, o‘lchami va yangilanish vaqtini tekshiring.')
    result = {'id': key, 'kind': kind, 'title': title, 'size': size, 'interval': interval}
    if kind != 'instagram':
        result['url'] = https(data.get('url', ''))
    if kind in ('json', 'web'):
        field = str(data.get('field', '')).strip()
        if len(field) > 120:
            raise ValueError('Maydon 120 belgidan oshmasin.')
        if kind == 'json' and field and not re.fullmatch(r'[\w-]+(?:\.[\w-]+){0,11}', field):
            raise ValueError('JSON maydonini nuqtalar bilan yozing. Masalan, data.total.')
        if kind == 'web' and not re.fullmatch(r'(?:[a-zA-Z][\w-]*|[.#][\w-]+)', field):
            raise ValueError('Sahifa elementi uchun h1, #total yoki .price kabi tanlov kiriting.')
        result['field'] = field
    return result


def change(operation, args):
    with FileLock(str(STORE) + '.lock', timeout=8):
        state = load()
        rows = state['widgets']
        index = next((i for i, row in enumerate(rows) if row['id'] == args.get('id')), -1)
        if operation == 'save':
            if args.get('id') and index < 0:
                raise ValueError('Vidjet topilmadi.')
            if index < 0 and len(rows) >= 24:
                raise ValueError('Dunyoga 24 tagacha vidjet qo‘shish mumkin.')
            row = widget(args, rows[index]['id'] if index >= 0 else uuid4().hex)
            if index >= 0:
                rows[index] = row
            else:
                rows.append(row)
        elif operation == 'remove' and index >= 0:
            rows.pop(index)
        elif operation == 'move' and index >= 0:
            direction = args.get('direction')
            if direction not in ('up', 'down'):
                raise ValueError('Yo‘nalishni tekshiring.')
            target = index + (1 if direction == 'down' else -1)
            if 0 <= target < len(rows):
                rows[index], rows[target] = rows[target], rows[index]
        elif operation == 'visibility' and args.get('id') in BUILT_INS:
            hidden = set(state['hidden'])
            if args.get('visible') is True:
                hidden.discard(args['id'])
            else:
                hidden.add(args['id'])
            state['hidden'] = sorted(hidden)
        else:
            raise ValueError('Vidjet yoki amal topilmadi.')
        private_json(STORE, state)
        return state


def public_ip(value):
    address = ipaddress.ip_address(value)
    return address.is_global and not address.is_multicast


class PublicResolver(ThreadedResolver):
    async def resolve(self, host, port=0, family=0):
        records = await super().resolve(host, port, family)
        if not records or any(not public_ip(row['host']) for row in records):
            raise OSError('Widget sources must use public network addresses')
        return records


async def source(url):
    host = urlsplit(https(url)).hostname
    try:
        public = public_ip(host)
    except ValueError:
        public = True  # The connector validates all resolved addresses before connecting.
    if not public:
        raise ValueError('Ma’lumot manbasi ochiq internet manzilida bo‘lishi kerak.')
    resolver = PublicResolver()
    try:
        connector = aiohttp.TCPConnector(resolver=resolver)
        async with aiohttp.ClientSession(connector=connector, timeout=aiohttp.ClientTimeout(total=12)) as http:
            async with http.get(url, allow_redirects=False) as response:
                if response.status != 200:
                    raise ValueError(f'Manba HTTP {response.status} qaytardi. Yakuniy ochiq manzilni kiriting.')
                body = bytearray()
                async for chunk in response.content.iter_chunked(32768):
                    body.extend(chunk)
                    if len(body) > MAX_SOURCE:
                        raise ValueError('Manba hajmi 512 KB dan oshdi.')
                return bytes(body)
    except (aiohttp.ClientError, OSError, TimeoutError):
        raise ValueError('Manbadan ma’lumot kelmadi. Havolani tekshiring.') from None
    finally:
        await resolver.close()


def feed(body):
    if re.search(rb'<!\s*(?:DOCTYPE|ENTITY)', body.replace(b'\x00', b''), re.I):
        raise ValueError('RSS manbasi xavfsiz XML formatida bo‘lishi kerak.')
    try:
        root = ElementTree.fromstring(body)
    except ElementTree.ParseError:
        raise ValueError('Manba haqiqiy RSS yoki Atom fayli bo‘lishi kerak.') from None
    if root.tag.rsplit('}', 1)[-1] not in ('rss', 'RDF', 'feed'):
        raise ValueError('RSS yoki Atom manzili kerak.')
    result = []
    for item in root.iter():
        if item.tag.rsplit('}', 1)[-1] not in ('item', 'entry'):
            continue
        title = item.findtext('{*}title', '').strip()[:220]
        link = item.find('{*}link')
        row = {'label': title}
        if link is not None:
            try:
                row['url'] = https((link.get('href') or link.text or '').strip())
            except ValueError:
                pass
        if title:
            result.append(row)
        if len(result) == 8:
            break
    return result


def json_rows(body, field):
    try:
        data = json.loads(body)
        for part in field.split('.') if field else []:
            data = data[int(part)] if isinstance(data, list) else data[part]
    except (KeyError, ValueError, IndexError, TypeError, RecursionError):
        raise ValueError('JSON manbasi yoki ko‘rsatilgan maydonni tekshiring.') from None
    if isinstance(data, dict):
        return [{'label': str(key)[:100], 'value': str(value)[:380]} for key, value in list(data.items())[:8]]
    if isinstance(data, list):
        return [{'label': str(item)[:380]} for item in data[:8]]
    return [{'label': 'Qiymat', 'value': str(data)[:380]}]


class PageText(HTMLParser):
    """Extract text for a simple tag, CSS id or class without executing the page."""

    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta',
            'param', 'source', 'track', 'wbr'}
    SKIP = {'script', 'style', 'template', 'noscript'}

    def __init__(self, field):
        super().__init__(convert_charrefs=True)
        self.field = field
        self.tags = []
        self.matches = []
        self.rows = []

    def handle_starttag(self, tag, attributes):
        if tag in self.VOID or len(self.rows) >= 8:
            return
        if len(self.tags) >= 64:
            raise ValueError('Sahifa tuzilishi bu vidjet uchun juda chuqur.')
        self.tags.append(tag)
        attrs = dict(attributes)
        if self.field.startswith('#'):
            matches = attrs.get('id') == self.field[1:]
        elif self.field.startswith('.'):
            matches = self.field[1:] in (attrs.get('class') or '').split()
        else:
            matches = tag == self.field.lower()
        if matches and not self.SKIP.intersection(self.tags):
            self.matches.append((len(self.tags), []))

    def handle_endtag(self, tag):
        if tag not in self.tags:
            return
        while self.tags:
            closing_tag = self.tags.pop()
            while self.matches and self.matches[-1][0] > len(self.tags):
                _, parts = self.matches.pop()
                text = ' '.join(' '.join(parts).split())[:380]
                if text and len(self.rows) < 8:
                    self.rows.append({'label': text})
            if closing_tag == tag:
                break

    def handle_data(self, data):
        if self.matches and not self.SKIP.intersection(self.tags):
            for _, parts in self.matches:
                if len(parts) < 60:
                    parts.append(data[:380])


def web_rows(body, field):
    document = PageText(field)
    document.feed(body.decode('utf-8', errors='replace'))
    document.close()
    if not document.rows:
        raise ValueError('Bu element sahifa HTML’ida topilmadi. Manzil va tanlovni tekshiring.')
    return document.rows


async def read(row):
    kind = row['kind']
    if kind == 'instagram':
        from .instagram_tools import run

        report = await run('insights', {'limit': 1})
        profile = report['profile']
        rows = [{'label': '@' + profile['username']},
                {'label': 'Obunachilar', 'value': profile.get('followers_count')},
                {'label': 'Nashrlar', 'value': profile.get('media_count')}]
        labels = {'reach': 'Qamrov', 'views': 'Ko‘rishlar', 'total_interactions': 'Faollik'}
        for metric in report['insights']:
            value = (metric.get('total_value') or {}).get('value')
            if value is None and metric.get('values'):
                value = metric['values'][-1].get('value')
            rows.append({'label': labels.get(metric['name'], metric['name']), 'value': value})
        return rows
    body = await source(row['url'])
    if kind == 'feed':
        return feed(body)
    if kind == 'web':
        return web_rows(body, row['field'])
    return json_rows(body, row.get('field', ''))


def dispatch(operation, args):
    if operation == 'list':
        return load()
    if operation != 'read':
        return change(operation, args)
    row = next((row for row in load()['widgets'] if row['id'] == args.get('id')), None)
    if row is None or row['kind'] not in ('feed', 'json', 'web', 'instagram'):
        raise ValueError('Yangilanadigan vidjet topilmadi.')
    return {'rows': asyncio.run(read(row)), 'fetched_at': int(time.time())}


def command(argv):
    import argparse
    from .telegram_task_tools import scope_file

    parser = argparse.ArgumentParser(prog='a01 world-widgets')
    parser.add_argument('scope')
    parser.add_argument('operation', choices=('list', 'save', 'move', 'remove', 'visibility', 'read'))
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        grant = json.loads(scope_file(args.scope).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        grant = {}
    if not grant.get('instagram_owner') or grant.get('expires', 0) <= time.time():
        raise ValueError('Bu vazifa Dunyo sozlamalarini boshqara olmaydi.')
    if args.input.stat().st_size > 12000:
        raise ValueError('Vidjet sozlamalari juda katta.')
    data = json.loads(args.input.read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict):
        raise ValueError('Vidjet sozlamasi JSON obyekt bo‘lishi kerak.')
    return dispatch(args.operation, data)
