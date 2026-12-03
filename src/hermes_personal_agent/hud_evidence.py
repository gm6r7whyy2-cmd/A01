"""Public HUD evidence shared by text and both live voice providers."""
import base64
import time

from . import observations
from .desktop_cameras import Frame, analyze, vision_provider
from .hud_signals import Signals


def read_news(query=''):
    data = Signals().snapshot(refresh=True,include_graph=False)
    rows = [r for r in data['items'] if r.get('kind')=='news' and r.get('language')=='uz']
    words = query.casefold().split()[:15]
    rows.sort(key=lambda r: sum(w in (r['title']+' '+r['detail']).casefold() for w in words),reverse=True)
    return {'feeds':data['feeds'],'articles':[
        {k:r.get(k) for k in ('title','detail','source','url','at')} for r in rows[:12]]}


def cameras():
    return {**{'Toshkent · '+r[0]:(observations.tashkent_camera,r) for r in observations.CITY_CAMERAS},
            **{'Amirsoy · '+r[1]:(observations.amirsoy,r) for r in observations.AMIRSOY}}


def camera_answer(name,question):
    if name not in cameras() or not 1 <= len(question.strip()) <= 1000:
        raise ValueError('Ro‘yxatdan kamera tanlang va savolni kiriting.')
    provider,key = vision_provider()
    if not key:
        raise ValueError('Kadr tahlili uchun ovoz sozlamalarida Gemini yoki OpenAI kalitini ulang.')
    fetch, view = cameras()[name]
    try:
        row = fetch(view)[0]
    except Exception:
        raise ValueError('Kameradan yangi kadr kelmadi.') from None
    if not row.get('captured') or not row.get('image_url','').startswith('data:image/jpeg;base64,'):
        raise ValueError('Kameradan yangi kadr kelmadi.')
    frame = Frame(base64.b64decode(row['image_url'].split(',',1)[1],validate=True),row['at'],time.monotonic(),row['id'])
    return {'answer':analyze(provider,key,question,[(name,frame)]),'at':row['at'],'url':row['url'],'camera':name}
