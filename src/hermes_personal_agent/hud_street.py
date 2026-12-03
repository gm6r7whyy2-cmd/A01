"""Render one explicitly opened street-level viewport from cached OSM tiles."""
import base64
import io
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .database import connect
from .hud_signals import Signals
from .voice_common import STATE

ZOOM = 17
TILE = 256
DEFAULT_TTL = 7 * 86400
USER_AGENT = 'Yordamchi-HUD/1.0 (+https://github.com/xamidjonovk/AgentOS)'


def get_tile(db_path, x, y, zoom=ZOOM):
    from PIL import Image
    tile_id = f'{zoom}/{x}/{y}'
    now = time.time()
    with connect(db_path) as db:
        old = db.execute('SELECT * FROM tiles WHERE id=?', (tile_id,)).fetchone()
    if old and old['expires'] > now:
        return Image.open(io.BytesIO(old['image'])).convert('RGB')
    headers = {'User-Agent': USER_AGENT, 'Accept': 'image/png'}
    if old and old['etag']:
        headers['If-None-Match'] = old['etag']
    if old and old['modified']:
        headers['If-Modified-Since'] = old['modified']
    request = Request('https://tile.openstreetmap.org/' + tile_id + '.png', headers=headers)
    try:
        with urlopen(request, timeout=6) as response:
            content, metadata = response.read(300001), response.headers
    except HTTPError as error:
        if error.code != 304 or not old:
            raise
        content, metadata = old['image'], error.headers
    if len(content) > 300000 or not content.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Ko‘cha xaritasi tasviri olinmadi.')
    with Image.open(io.BytesIO(content)) as tile:
        if tile.size != (TILE, TILE):
            raise ValueError('Ko‘cha xaritasi tasviri olinmadi.')
        result = tile.convert('RGB')
    age = re.search(r'max-age=(\d+)', metadata.get('Cache-Control', ''))
    expires = now + (int(age[1]) if age else DEFAULT_TTL)
    with connect(db_path) as db:
        db.execute('INSERT OR REPLACE INTO tiles VALUES (?,?,?,?,?)',
                   (tile_id, content, expires, metadata.get('ETag') or (old['etag'] if old else ''),
                    metadata.get('Last-Modified') or (old['modified'] if old else '')))
    return result


def street_view():
    from PIL import Image
    location = Signals().get('location')
    if not location or not -85 <= location['lat'] <= 85:
        raise ValueError('Bu joy uchun ko‘cha xaritasi mavjud emas.')
    return viewport(location['lat'],location['lon'],ZOOM,TILE)


def viewport(lat,lon,zoom,size):
    from PIL import Image
    if not (-85 <= lat <= 85 and -180 <= lon <= 180):
        raise ValueError('Xarita koordinatalari noto‘g‘ri.')
    span = 1 << zoom
    px = (lon + 180) / 360 * span
    py = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * span
    left, top = round(px * TILE) - size//2, round(py * TILE) - size//2
    tx, ty = left // TILE, top // TILE
    db_path = STATE / 'hud-map-cache.sqlite3'
    with connect(db_path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS tiles (id TEXT PRIMARY KEY,image BLOB NOT NULL,expires REAL NOT NULL,etag TEXT,modified TEXT)')
        db.execute('DELETE FROM tiles WHERE expires<?', (time.time() - 30*86400,))
    with ThreadPoolExecutor(max_workers=4) as pool:
        count=size//TILE+1
        tiles = [(dx, dy, pool.submit(get_tile, db_path, (tx+dx) % span, max(0,min(span-1,ty+dy)), zoom))
                 for dx in range(count) for dy in range(count)]
        sheet = Image.new('RGB', (TILE*count, TILE*count))
        for dx, dy, tile in tiles:
            sheet.paste(tile.result(), (dx*TILE, dy*TILE))
    x, y = left % TILE, top % TILE
    viewport = sheet.crop((x, y, x+size, y+size))
    buffer = io.BytesIO()
    viewport.save(buffer, format='PNG')
    return {'image': base64.b64encode(buffer.getvalue()).decode('ascii')}
