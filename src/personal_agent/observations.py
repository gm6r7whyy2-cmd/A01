"""Public camera frames and airborne airline positions, timestamped by their publisher."""
import base64
import json
import os
import subprocess
import shutil
import math
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, urlopen

AIRLINES = set('BAW AFR DLH KLM THY UAE QTR SIA UAL DAL AAL SWA AIC KZR AXK THY QAZ HYT TJK SOM ADB AZA AZG AHY ANA JAL QFA CPA EZY RYR SAS FIN AIC IBE ETH UZB'.split())
REGIONS = {'Toshkent': (41.26,69.28), 'Samarqand': (39.70,66.98), 'Olmaota': (43.35,77.04),
           'Bishkek': (43.06,74.48), 'Dushanbe': (38.54,68.82), 'London': (51.47, -.45), 'New York': (40.64, -73.78),
           'Istanbul': (41.27, 28.75), 'Singapore': (1.36, 103.99)}
CAMERAS = [
    ('Fintraffic', 'fi:C0150301', 'Inkoo · Finlandiya', 'Fintraffic / Digitraffic', 60.05374, 23.99616,
     'https://weathercam.digitraffic.fi/C0150301.jpg'),
    ('USGS', 'us:KW', 'Kīlauea · Gavayi', 'USGS / HVO', 19.41, -155.29,
     'https://volcanoes.usgs.gov/cams/KWcam/images/M.jpg'),
    ('Yellowstone', 'nps:old-faithful', 'Old Faithful · Yellowstone', 'Yellowstone / NPS', 44.46, -110.83,
     'https://cdn.pixelcaster.com/public.pixelcaster.com/snapshots/yellowstone-old-faithful/latest_1920x.jpg'),
    ('Rainier', 'nps:rainier', 'Paradise · Rainier', 'National Park Service', 46.79, -121.74,
     'https://www.nps.gov/webcams-mora/mountain.jpg'),
    ('Whakatāne', 'nz:whakatane', 'Whakatāne · GeoNet', 'GeoNet', -37.95, 177.0,
     'https://images.geonet.org.nz/volcano/cameras/latest/whakatane.jpg'),
]
STATIONS = [('davis', -68.58, 77.97), ('mawson', -67.60, 62.87),
            ('casey', -66.28, 110.53)]

# Panoramic feeds published in the resort's official camera gallery.
OI_QARAGAI_URL = 'https://oiqaragai.com/ru/live'
OI_QARAGAI_CAMERAS = (
    ('6870f9f94a5f3', 'Aqtas · F yuqori stansiya', 43.18, 77.16),
    ('689f50e8384aa', 'Aqtas · Osmon arg‘imchog‘i', 43.18, 77.16),
    ('69e4874e35a64', 'Aqtas · Birlik ko‘prigi', 43.18, 77.16),
    ('67d3bf2f1365e', 'Aqtas · G yuqori stansiya', 43.18, 77.16),
    ('67d2e7928082f', 'Aqtas · G quyi stansiya', 43.18, 77.16),
    ('6480555a49df5', 'Oi-Qaragai · Irbis yonbag‘ri', 43.18, 77.16),
    ('5eea136cb1259', 'Oi-Qaragai · 1820 panoramasi', 43.18, 77.16),
    ('5eea13b9a2033', 'Oi-Qaragai · Aport Alatau', 43.18, 77.16),
    ('618a37bca3032', 'Oi-Qaragai · C kanat yo‘li', 43.18, 77.16),
)


def oi_qaragai():
    # IPCamLive's public preview endpoint refreshes about every two minutes.
    version = int(datetime.now(timezone.utc).timestamp()) // 120
    return [dict(id='kz:oi-qaragai:'+alias, kind='camera', topic='Tog‘ kamerasi', title=title,
                 source='Oi-Qaragai', place='Olmaota viloyati', lat=lat, lon=lon, url=OI_QARAGAI_URL,
                 image_url=f'https://ipcamlive.com/player/snapshot.php?alias={alias}&v={version}',
                 player_url=f'https://g2.ipcamlive.com/player/player.php?alias={alias}&autoplay=1',
                 detail='Kurort e’lon qilgan jonli efir va so‘nggi kamera kadri.')
            for alias, title, lat, lon in OI_QARAGAI_CAMERAS]


def request(url, method='GET'):
    headers = {'User-Agent': 'Yordamchi-HUD/0.8 (+https://github.com/xamidjonovk/A01)'}
    return urlopen(Request(url, method=method, headers=headers), timeout=7)


def fetch(url):
    with request(url) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError('Feed too large')
    return json.loads(raw)


def flights(region):
    lat, lon = REGIONS[region]
    feed = fetch(f'https://api.adsb.lol/v2/point/{lat}/{lon}/90')
    observed = float(feed['now'])
    if observed > 10**12:
        observed /= 1000
    items = []
    for plane in feed['ac']:
        name = (plane.get('flight') or '').strip()
        if not re.fullmatch(r'[A-Z]{3}[0-9][A-Z0-9]{0,4}', name) or name[:3] not in AIRLINES:
            continue
        alt = plane.get('alt_baro')
        if not isinstance(alt, (int, float)) or not alt > 500 or not all(
            isinstance(plane.get(k), (int, float)) and math.isfinite(plane[k]) for k in ('lat','lon','seen_pos')):
            continue
        stamp = datetime.fromtimestamp(observed-plane['seen_pos'], timezone.utc).isoformat()
        items.append(dict(id='flight:'+name, title=name, lat=plane['lat'], lon=plane['lon'],
                          altitude_m=round(alt*.3048),heading=plane.get('track'),speed_kmh=round(plane['gs']*1.852) if isinstance(plane.get('gs'),(int,float)) else None,
                          kind='flight', topic='Parvoz', source='ADSB.lol', place=region, at=stamp,
                          detail=f'{region} hududi · {round(alt*.3048):,} m · {plane.get("t") or "Samolyot"}'))
        if len(items) == 6:
            break
    return items


def singapore():
    row = fetch('https://api.data.gov.sg/v1/transport/traffic-images')['items'][0]
    items = []
    for cam in row['cameras'][:6]:
        url = cam['image']
        if urlsplit(url).scheme == 'https' and urlsplit(url).hostname == 'images.data.gov.sg':
            items.append(dict(id='sg:'+cam['camera_id'], kind='camera', topic='Kamera', title='Singapur · '+cam['camera_id'],
                              source='LTA / data.gov.sg', at=cam['timestamp'], image_url=url, detail='Yo‘l kamerasi',
                              lat=cam['location']['latitude'], lon=cam['location']['longitude']))
    return items


def camera(identity, title, publisher, lat, lon, url):
    with request(url, 'HEAD') as response:
        if response.headers.get_content_type() not in {'image/jpeg', 'application/octet-stream'}:
            raise ValueError('Image unavailable')
        timestamp = parsedate_to_datetime(response.headers['Last-Modified'])
    return [dict(id=identity, title=title, kind='camera', topic='Kamera', at=timestamp.isoformat(), source=publisher,
                 lat=lat, lon=lon, image_url=url+'?v='+str(int(timestamp.timestamp())),
                 detail='Manba e’lon qilgan so‘nggi kadr')]


def antarctic(station, lat, lon):
    with request(f'https://www.antarctica.gov.au/antarctic-operations/webcams/{station}/') as response:
        page = response.read(500_000).decode('utf-8')
    match = re.search(rf'src="(https://images\.antarctica\.gov\.au/webcams/{station}/[\w/.-]+\.jpg)"', page)
    if not match:
        raise ValueError('No camera frame')
    return camera('aad:'+station, station.title()+' · AAD', 'Australian Antarctic Division', lat, lon, match.group(1))


def regional_weather():
    places=[('Toshkent',41.31,69.28),('Samarqand',39.65,66.96),('Nukus',42.46,59.61),
            ('Bishkek',42.87,74.60),('Dushanbe',38.56,68.79),('Olmaota',43.24,76.89)]
    lat=','.join(str(p[1]) for p in places)
    lon=','.join(str(p[2]) for p in places)
    payload=fetch(f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}'
                  '&current=temperature_2m,wind_speed_10m&timezone=GMT')
    result=[]
    for (name,y,x),observation in zip(places,payload):
        now=observation['current']
        temp,wind=now['temperature_2m'],now['wind_speed_10m']
        if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in (temp,wind)):continue
        result.append(dict(id='weather:'+name,kind='weather',topic='Ob-havo',source='Open-Meteo',
                           title=f'{name} · {round(temp)} °C',place=name,lat=y,lon=x,at=now['time']+'Z',
                           symbol=f'{round(temp)}°',detail=f'Model hisoblagan harorat {temp} °C · shamol {wind} km/soat.'))
    return result


AMIRSOY = [
    ('north','Shimoliy yonbag‘ir','7c8231e409fe4d5f9450384993720b5e',2,41.468,69.954),
    ('south','Janubiy yonbag‘ir','b65cb31c58e44e308d6807c45db86520',3,41.468,69.954),
    ('base','Quyi stansiya','3d01802be4b544c8b4e64aea00e76e6e',1,41.487,69.943),
]


def camera_bytes(url, limit):
    # Windows' curl uses the system TLS certificate store, like WebView2.
    if os.name == 'nt' and shutil.which('curl.exe'):
        return subprocess.run(['curl.exe','--proto','=https','--fail','--silent','--max-time','6',
                               '--max-filesize',str(limit),url],capture_output=True,check=True,
                              timeout=8,creationflags=subprocess.CREATE_NO_WINDOW).stdout
    with request(url) as response:
        raw=response.read(limit+1)
    if len(raw)>limit:
        raise ValueError('Kamera javobi juda katta')
    return raw


CITY_CAMERAS = [
    ('Yangi Baxt','/uz/live/1185',41.263695,69.374809,'YangiBaht'),
    ('San’at','/uz/landing/sanat',41.283238,69.306266,'sanat'),
    ('Jomiy','/uz/landing/jomiy',41.352487,69.254926,'Jomiy'),
    ('4U Tashkent','/uz/live/9262',41.327203,69.318394,'4youTashkent'),
    ('Voha','/uz/live/1187',41.31679,69.34717,'Voha'),
    ('Botanika Saroyi','/uz/live/1084',41.349876,69.330564,'botanika-saroyi-2-1'),
]


def capture_stream(item,live):
    listing=camera_bytes(live,90000).decode()
    segments=[line.strip() for line in listing.splitlines() if line.strip() and not line.startswith('#')]
    if not listing.startswith('#EXTM3U') or not segments:return
    if '#EXT-X-ENDLIST' not in listing:
        item['live_url']=live
    segment=urljoin(live,segments[-1])
    if urlsplit(segment).netloc!=urlsplit(live).netloc or urlsplit(segment).scheme!='https':return
    raw=camera_bytes(segment,10_000_000)
    import imageio_ffmpeg
    decoder=imageio_ffmpeg.get_ffmpeg_exe()
    result=subprocess.run([decoder,'-hide_banner','-loglevel','error','-protocol_whitelist','pipe',
                           '-f','mpegts','-i','pipe:0','-frames:v','1','-vf','scale=400:-2',
                           '-c:v','mjpeg','-f','image2pipe','pipe:1'],input=raw,capture_output=True,timeout=6,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode==0 and result.stdout.startswith(b'\xff\xd8'):
        item.update(image_url='data:image/jpeg;base64,'+base64.b64encode(result.stdout).decode(),
                    at=datetime.now(timezone.utc).isoformat(),preview=False,captured=True,
                    detail='Kamera oqimidan olingan so‘nggi kadr. Vaqt kadrni olish paytini bildiradi.')


def tashkent_camera(view, *, require_frame=True):
    name,page,lat,lon,path=view
    item=dict(id='uz:nrg:'+path,kind='camera',topic='Shahar kamerasi',title='Toshkent · '+name,
              source='NRG-BI',place='Toshkent',lat=lat,lon=lon,url='https://nrg-bi.uz'+page)
    try:
        capture_stream(item,f'https://hls.datateam.kz:8456/hls/{path}/stream.m3u8')
    except (OSError, ValueError, subprocess.SubprocessError, ImportError):
        if require_frame:
            raise
    if require_frame and not item.get('captured'):
        raise ValueError('Kamera kadri kelmadi')
    # NRG-BI plays these streams on its own site, which the CDN allows as the browser origin.
    if item.pop('live_url', None):
        item['source_live']=True
    return [item]


def amirsoy(view):
    key,label,device,poster,lat,lon=view
    item=dict(id='uz:amirsoy:'+key,kind='camera',topic='Tog‘ kamerasi',title='Amirsoy · '+label,source='Amirsoy / Snowbro',
              place='Bo‘stonliq · kurort hududi',lat=lat,lon=lon,preview=True,url='https://snowbro.uz/#cameras',
              image_url=f'https://www.amirsoy.com/img/webcams/webcam-{poster}.png',
              detail='Kurort galereyasidagi surat. Kameraning joriy holati rasmiy pleyerda ko‘rinadi.')
    try:
        info=json.loads(camera_bytes('https://ipeye.ru/webs/stream_info.php?devid='+device,16000))
        host=info.get('server','')
        if info.get('status')!=1 or not re.fullmatch(r'[a-z0-9-]+\.ipeye\.ru',host):
            return [item]
        live=f'https://{host}/api/v1/stream/{device}/hls/index.m3u8'
        capture_stream(item,live)
    except (OSError,ValueError,IndexError,subprocess.SubprocessError,ImportError):
        pass
    return [item]


def house_stream():
    from zoneinfo import ZoneInfo
    today=datetime.now(ZoneInfo('America/New_York')).strftime('%Y%m%d')
    events=fetch('https://liveproxy-azapp-prod-eastus2-003.azurewebsites.net/broadcastevents/'+today)
    for event in reversed(events):
        if str(event.get('isLiveBroadcast')).lower()!='true' or event.get('endDate'):
            continue
        for file in event.get('asset',{}).get('files',[]):
            url=file.get('url','').split('#')[0]
            if file.get('type')=='HLS' and url.startswith('https://houseliveprod-') and urlsplit(url).hostname.endswith('.a01.azurefd.net'):
                return url
    return ''


def assemblee_stream():
    with request('https://videos.assemblee-nationale.fr/direct.1') as response:
        page=response.read(500_000).decode('utf-8',errors='replace')
    match=re.search(r'id="link2" href="https?://(assemblee-nationale\.akamaized\.net/live/[\w/-]+\.m3u8)"',page)
    return 'https://'+match[1] if match else ''


def observations():
    from xml.etree.ElementTree import ParseError

    from .atlas_feeds import (LIVE_PAGES, VIDEO_CHANNELS, channel_videos, current_video, disaster_alerts,
                              earthquakes, natural_events)

    with ThreadPoolExecutor(max_workers=16) as pool:
        sources={key:pool.submit(reader) for key,reader in [('house_stream',house_stream),('assemblee_stream',assemblee_stream)]}
        live = {key: pool.submit(current_video, key, url) for key, url in LIVE_PAGES.items()}
        jobs = {'USGS Earthquakes': pool.submit(earthquakes), 'NASA EONET': pool.submit(natural_events),
                'GDACS': pool.submit(disaster_alerts)}
        for channel in VIDEO_CHANNELS:
            jobs[channel[0]] = pool.submit(channel_videos, channel)
        jobs.update({region: pool.submit(flights, region) for region in REGIONS})
        jobs['Open-Meteo'] = pool.submit(regional_weather)
        for city in CITY_CAMERAS:
            jobs['Toshkent · '+city[0]]=pool.submit(tashkent_camera,city,require_frame=False)
        for view in AMIRSOY:
            jobs['Amirsoy · '+view[1]]=pool.submit(amirsoy,view)
        jobs['LTA'] = pool.submit(singapore)
        for source, *args in CAMERAS:
            jobs[source] = pool.submit(camera, *args)
        for station, lat, lon in STATIONS:
            jobs[station] = pool.submit(antarctic, station, lat, lon)
        items, unavailable = oi_qaragai(), []
        for source, future in jobs.items():
            try:
                items.extend(dict(item, feed=source) for item in future.result())
            except (OSError, ValueError, KeyError, IndexError, TypeError, OverflowError, ParseError, subprocess.SubprocessError):
                unavailable.append(source)
        # Order each feed by great-circle distance from Tashkent and merge duplicate aircraft.
    def distance(item):
        a,b=map(math.radians,(item['lat'],item['lon']))
        return 1-(math.sin(.721)*math.sin(a)+math.cos(.721)*math.cos(a)*math.cos(b-math.radians(69.28)))
    rows={}
    for item in items:
        if item['id'] not in rows or item.get('at','')>rows[item['id']].get('at',''):
            rows[item['id']]=item
    political={}
    for key,source in sources.items():
        try:
            political[key]=source.result()
        except (OSError,ValueError,TypeError,KeyError):
            political[key]=''
    live_videos = {}
    for key, future in live.items():
        try:
            live_videos[key] = future.result()
        except (OSError, ValueError):
            continue
    return {'items':sorted(rows.values(),key=distance),'unavailable':unavailable,'live_videos':live_videos,**political}



def boston_buses():
    feed=fetch('https://api-v3.mbta.com/vehicles?filter%5Broute%5D=1')
    vehicles=[]
    for row in feed.get('data',[]):
        data=row['attributes']
        if not all(isinstance(data.get(k),(int,float)) and math.isfinite(data[k]) for k in ('latitude','longitude')):
            continue
        vehicles.append(dict(id=row['id'],label=data['label'] or row['id'],lat=data['latitude'],
                             lon=data['longitude'],at=data['updated_at'],direction=data['direction_id'],
                             status=data['current_status']))
    return vehicles
