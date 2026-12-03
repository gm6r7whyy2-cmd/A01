"""OpenRouter model catalogs and the dedicated audio endpoints."""
import asyncio
import base64
import time

import aiohttp
from .voice_common import configured_secret

BASE = 'https://openrouter.ai/api/v1'
AUTO = {'id': 'openrouter/auto', 'name': 'OpenRouter Auto'}
CATALOG_PATHS = {
    'chat': '/models?supported_parameters=tools',
    'stt': '/audio/transcriptions/models',
    'tts': '/audio/speech/models',
}
CATALOGS = {}


async def request(path, *, key=None, payload=None, audio=False, timeout=18):
    headers = {'Authorization': 'Bearer ' + key} if key else {}
    method = 'POST' if payload is not None else 'GET'
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as client:
            async with client.request(method, BASE + path, headers=headers,
                                      json=payload, allow_redirects=False) as response:
                if response.status != 200:
                    messages = {
                        401: 'OpenRouter API kalitini tekshiring.',
                        402: 'OpenRouter balansini tekshiring.',
                        429: 'OpenRouter so‘rovlar limiti. Birozdan keyin qayta urining.',
                    }
                    raise ValueError(messages.get(response.status,
                        f'OpenRouter so‘rovni rad etdi ({response.status}). Model sozlamasini tekshiring.'))
                if audio:
                    content = await response.read()
                    mime = response.headers.get('Content-Type', '')
                    if not content or not mime.startswith('audio/'):
                        raise ValueError('OpenRouter ovoz qaytarmadi.')
                    return content, mime
                return await response.json()
    except (aiohttp.ClientError, TimeoutError):
        raise ValueError('OpenRouter bilan aloqa o‘rnatilmadi.') from None


def catalog_rows(kind, models):
    rows = {AUTO['id']: AUTO} if kind == 'chat' else {}
    for model in models:
        identifier = model['id']
        row = {'id': identifier, 'name': model.get('name') or identifier}
        if kind == 'tts':
            inputs = {item.get('type') for item in model['input_modalities']}
            speech = next((item for item in model['output_modalities'] if item['type'] == 'speech'), {})
            parameters = speech.get('supported_parameters', {})
            voices = parameters.get('voice', {}).get('values', [])
            formats = parameters.get('response_format', {}).get('values', [])
            if 'text' not in inputs or not voices:
                continue
            output = next((value for value in ('mp3', 'wav', 'pcm') if value in formats), '')
            if not output:
                continue
            row.update(voices=voices, format=output)
        rows[identifier] = row
    return list(rows.values())


async def catalog(kind):
    cached = CATALOGS.get(kind)
    if cached and time.monotonic() - cached[0] < 600:
        return cached[1]
    try:
        result = await request(CATALOG_PATHS[kind], timeout=8)
        rows = catalog_rows(kind, result['data'])
    except ValueError:
        if cached:
            return cached[1]
        raise
    CATALOGS[kind] = time.monotonic(), rows
    return rows


async def speech_catalog():
    stt, tts = await asyncio.gather(catalog('stt'), catalog('tts'))
    return {'stt': stt, 'tts': tts}


def api_key(key=None):
    key = key or configured_secret('OPENROUTER_API_KEY')
    if not key:
        raise ValueError('Ulanishlarda OpenRouter API kalitini saqlang.')
    return key


async def transcribe(content, extension, model, *, key=None):
    result = await request('/audio/transcriptions', key=api_key(key), timeout=65, payload={
        'model': model, 'response_format': 'json',
        'input_audio': {'format': extension, 'data': base64.b64encode(content).decode('ascii')},
    })
    return (result.get('text') or '').strip()


async def synthesize(text, model, voice, output, *, key=None):
    return await request('/audio/speech', key=api_key(key), audio=True, timeout=90, payload={
        'model': model, 'input': text, 'voice': voice, 'response_format': output,
    })
