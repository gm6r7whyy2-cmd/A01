"""Private Bot API pairing and owner-only chat without a Telegram user session."""
import asyncio
import base64
import io
import hashlib
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import aiohttp
from filelock import FileLock

from .setup_wizard import private_json, save_secret
from .voice_common import STATE

STATE_FILE = STATE / 'telegram-bot.json'
PID_FILE = STATE / 'telegram-bot.pid.json'


def record():
    import json
    return json.loads(STATE_FILE.read_text(encoding='utf-8')) if STATE_FILE.exists() else {}


async def call(client, token, method, _form=None, **data):
    if not re.fullmatch(r'\d{5,16}:[A-Za-z0-9_-]{30,100}', token):
        raise ValueError('BotFather tokenini tekshiring.')
    try:
        payload = {'data':_form} if _form is not None else {'json':data}
        async with client.post(f'https://api.telegram.org/bot{token}/{method}', **payload) as response:
            result = await response.json()
            if response.status == 409:
                raise ValueError('Bot boshqa joyda ishlayapti. Avval o‘sha nusxani to‘xtating.')
            if not result.get('ok'):
                from .knowledge import scrub
                reason = scrub(str(result.get('description') or ''))[:240]
                raise ValueError('Telegram so‘rovni rad etdi.' + (' ' + reason if reason else ''))
            return result['result']
    except (aiohttp.ClientError, TimeoutError):
        raise ValueError('Telegram bilan bog‘lanib bo‘lmadi.') from None


async def prepare(token):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as client:
        bot = await call(client, token, 'getMe')
        if (await call(client, token, 'getWebhookInfo')).get('url'):
            raise ValueError('Bu bot webhook ishlatyapti. BotFather’da Yordamchi uchun alohida bot yarating.')
    previous = record()
    if previous.get('chat_id') and previous.get('bot_id') == bot['id']:
        save_secret('TELEGRAM_BOT_TOKEN', token)
        return {'username': bot['username'], 'paired': True}
    return {'bot_id': bot['id'], 'username': bot['username'], 'code': secrets.token_urlsafe(24)}


async def pair(token, pending):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=18)) as client:
        updates = await call(client, token, 'getUpdates', timeout=10, offset=pending.get('offset', 0),
                             allowed_updates=['message'])
    for item in updates:
        pending['offset'] = item['update_id'] + 1
        msg = item.get('message', {})
        chat = msg.get('chat', {})
        if chat.get('type') != 'private' or msg.get('text') != '/start ' + pending['code']:
            continue
        save_secret('TELEGRAM_BOT_TOKEN', token)
        private_json(STATE_FILE, {'bot_id':pending['bot_id'], 'username':pending['username'],
                                  'chat_id':chat['id'], 'offset':pending['offset']})
        return {'paired':True, 'username':pending['username']}
    return {'paired':False}


def attachment(msg):
    if msg.get('photo'):
        image = msg['photo'][-1]
        return image, 'Rasm.jpg', next((size for size in msg['photo'] if size.get('width',0) >= 260), image)
    options = {'video':'Video.mp4', 'video_note':'Dumaloq video.mp4', 'voice':'Ovoz.ogg',
               'audio':'Audio.mp3', 'animation':'Animatsiya.mp4', 'document':'Fayl'}
    for media, fallback in options.items():
        if item := msg.get(media):
            if media == 'audio' and item.get('mime_type') in ('audio/mp4','audio/x-m4a'):
                fallback = 'Audio.m4a'
            return item, item.get('file_name') or fallback, item.get('thumbnail')
    return None, '', None


async def download(client, token, item, path, limit=20 * 1024 * 1024):
    if item.get('file_size', 0) > limit:
        raise ValueError('Telegram fayli yuklab olish limitidan oshdi.')
    file = await call(client, token, 'getFile', file_id=item['file_id'])
    remote = file.get('file_path', '')
    if not re.fullmatch(r'[A-Za-z0-9_./-]+', remote) or any(part in ('', '.', '..') for part in remote.split('/')):
        raise ValueError('Telegram fayl manzilini qaytarmadi.')
    try:
        async with client.get(f'https://api.telegram.org/file/bot{token}/{remote}', allow_redirects=False) as response:
            if response.status != 200:
                raise ValueError('Telegram faylini yuklab bo‘lmadi.')
            with path.open('wb') as stream:
                async for block in response.content.iter_chunked(64 * 1024):
                    if stream.tell() + len(block) > limit:
                        raise ValueError('Telegram fayli yuklab olish limitidan oshdi.')
                    stream.write(block)
    except (aiohttp.ClientError, TimeoutError):
        raise ValueError('Telegram faylini yuklab bo‘lmadi.') from None


async def preview(client, token, thumb, path, directory):
    if not thumb:
        return ''
    try:
        if not path or thumb['file_id'] != path[1]:
            preview_path = directory / 'thumbnail.jpg'
            await download(client, token, thumb, preview_path, limit=2 * 1024 * 1024)
        else:
            preview_path = path[0]
        try:
            from PIL import Image
        except ImportError:
            raw = preview_path.read_bytes() if preview_path.stat().st_size <= 170_000 else b''
            return base64.b64encode(raw).decode('ascii') if raw.startswith(b'\xff\xd8\xff') else ''
        with Image.open(preview_path) as image:
            image.thumbnail((440, 230))
            buffer = io.BytesIO()
            image.convert('RGB').save(buffer, format='JPEG', quality=77)
        return base64.b64encode(buffer.getvalue()).decode('ascii')
    except (OSError, ValueError, KeyError):
        return ''


def command_for(text, username):
    head, _, body = text.partition(' ')
    command, _, target = head.partition('@')
    if target and target.casefold() != username.casefold():
        return '', ''
    return command, body.strip()


async def handle_message(client, token, state, msg, run_task):
    from .hud_signals import Signals, matched_topics
    from .knowledge import Knowledge, scrub
    from .media_knowledge import check_name, import_path
    from .office import read_file

    chat = msg.get('chat', {})
    owner = state['chat_id']
    chat_id = chat.get('id')
    group = chat.get('type') in ('group', 'supergroup')
    private = chat.get('type') == 'private' and chat_id == owner
    if not (group or private):
        return
    text = (msg.get('text') or msg.get('caption') or '').strip()
    command, body = command_for(text, state.get('username', ''))

    async def send(reply):
        await call(client, token, 'sendMessage', chat_id=owner, text=reply[:4000],
                   link_preview_options={'is_disabled': True})

    async def respond(task, path=None, fallback='AI javobi olinmadi.', *, voice=False):
        from .office import export_path

        options = {'attachments': (path,)} if path else {}
        result = await run_task(task, session_key='telegram-bot', **options)
        files = result.get('files', ())
        reply = result.get('text') or result.get('error') or ('Fayllar tayyor.' if files else fallback)
        voice_sent = False
        if voice and result.get('ok') and result.get('text'):
            from .voice_notes import speech_chunks, speech_settings, synthesize

            if speech_settings()['voice_note_replies']:
                try:
                    for chunk in speech_chunks(reply):
                        voice_path = await synthesize(chunk)
                        try:
                            form = aiohttp.FormData()
                            form.add_field('chat_id', str(owner))
                            with voice_path.open('rb') as voice_file:
                                form.add_field('voice', voice_file, filename='javob.ogg', content_type='audio/ogg')
                                await call(client, token, 'sendVoice', _form=form)
                        finally:
                            voice_path.unlink(missing_ok=True)
                    voice_sent = True
                except (ValueError, OSError, RuntimeError):
                    pass
        if not voice_sent:
            await send(reply)
        for file in files:
            try:
                output = export_path(file['path'])
                form = aiohttp.FormData()
                form.add_field('chat_id', str(owner))
                with output.open('rb') as stream:
                    form.add_field('document', stream, filename=output.name)
                    receipt = await call(client, token, 'sendDocument', _form=form)
                if not isinstance(receipt, dict) or not receipt.get('message_id'):
                    raise ValueError('Telegram fayl yuborilganini tasdiqlamadi.')
            except (ValueError, OSError):
                await send(f"«{file['name']}» Telegram orqali yuborilmadi. Natija: {file['path']}")

    from .workflows import Workflows
    from .desktop_rpc import scheduler_snapshot
    rules = []
    if group and state.get('bot_id') and not msg.get('from', {}).get('is_bot'):
        store = Workflows()
        account = f"bot:{state['bot_id']}"
        author = msg.get('from', {}).get('id')
        if author == owner and not msg.get('forward_origin') and state.get('username') and (
                re.search(r'(?<!\w)@'+re.escape(state['username'])+r'\b',text,re.I) or
                msg.get('reply_to_message',{}).get('from',{}).get('id') == state['bot_id']) and not command.startswith('/'):
            command, body = '/yordamchi', text
        if author == owner and not msg.get('forward_origin') and command in ('/guruh','/yordamchi','/bilim'):
            state.setdefault('group_titles', {})[str(chat_id)] = chat.get('title', str(chat_id))
            private_json(STATE_FILE,state)
            if command == '/guruh':
                return await send(f"Guruh ulandi: {chat.get('title','')} ({chat_id}).")
            if command == '/bilim':
                if body:
                    Knowledge().add_text(body[:75],body,trust='owner',uri=f"telegram:{chat_id}:{msg['message_id']}")
                    return await send('Ma’lumot xotiraga qo‘shildi.')
                return await send('/bilim dan keyin ma’lumot yozing.')
            source = msg if attachment(msg)[0] else msg.get('reply_to_message') or {}
            media, filename, _ = attachment(source)
            task = f"Current group ID {chat_id}, receiving account {account}. "
            if media:
                task += (body or 'Javob berilgan fayldagi mazmunni tushuntir.') + (
                    f"\nThe attachment is from group message {source['message_id']}.")
                with TemporaryDirectory(dir=STATE) as temp:
                    try:
                        path = Path(temp) / check_name(filename)
                        await download(client, token, media, path, limit=20_000_000)
                    except (ValueError, OSError, KeyError) as error:
                        return await send('Telegram fayli yuklanmadi. ' + scrub(str(error))[:260])
                    return await respond(task, path)
            if body:
                return await respond(task + body)
            return await send('/yordamchi dan keyin savol yozing yoki faylga javob bering.')
        if not scheduler_snapshot().get('paused'):
            rules = store.rules(account,chat_id)
        if (author == owner and str(chat_id) in state.get('group_titles',{}) and text and not text.startswith('/')
                and not msg.get('forward_origin') and not scheduler_snapshot().get('paused')):
            await asyncio.to_thread(Knowledge().add_text,'Telegram · '+chat.get('title','Guruh'),text,
                                    kind='conversation',trust='owner',uri=f"telegram:{chat_id}:{msg['message_id']}")
    if group:
        monitored = state.setdefault('monitored_groups', {})
        key = str(chat_id)
        if command in ('/kuzat', '/kuzat_off') and msg.get('from', {}).get('id') == owner:
            if command == '/kuzat_off':
                monitored.pop(key, None)
                private_json(STATE_FILE, state)
                return await send(f"«{chat.get('title', 'Guruh')}» kuzatuvi to‘xtatildi.")
            terms = list(dict.fromkeys(part.strip()[:60] for part in body.split(',') if part.strip()))[:15]
            if not terms:
                return await send('Guruhda /kuzat shoshilinch, hamkorlik, to‘lov shaklida kalit so‘zlar kiriting.')
            if key not in monitored and len(monitored) >= 30:
                return await send('30 tagacha guruh kuzatiladi. Avval boshqa guruhda /kuzat_off yuboring.')
            monitored[key] = terms
            private_json(STATE_FILE, state)
            return await send(f"«{chat.get('title', 'Guruh')}» kuzatuvi yoqildi. Mavzular: {', '.join(terms)}.")
        owner_media = (msg.get('from',{}).get('id') == owner and key in state.get('group_titles',{})
                       and not scheduler_snapshot().get('paused'))
        if (key not in monitored and not rules and not owner_media) or command in ('/kuzat', '/kuzat_off') or msg.get('from', {}).get('is_bot'):
            return
    elif msg.get('forward_origin') and not attachment(msg)[0]:
        if text:
            await asyncio.to_thread(Knowledge().add_text,'Telegram',text,kind='file',trust='document',
                                    uri=f"telegram:{chat_id}:{msg['message_id']}")
            return await send('Yo‘naltirilgan xabar manba sifatida saqlandi.')
        return
    elif command == '/start' and not msg.get('forward_origin'):
        return await send('Yordamchi ulandi. Savol yozing, fayl yuboring yoki /bilim matn orqali xotiraga ma’lumot qo‘shing.')
    elif command == '/bilim' and not msg.get('forward_origin'):
        if not body:
            return await send('Saqlash uchun /bilim dan keyin ma’lumot yozing.')
        Knowledge().add_text(body[:75], body, kind='note', trust='owner', uri=f"telegram:{chat_id}:{msg['message_id']}")
        return await send('Ma’lumot xotiraga qo‘shildi.')

    media, name, thumb = attachment(msg)
    uri = f"telegram:{chat_id}:{msg['message_id']}"
    with TemporaryDirectory(dir=STATE) as temp:
        directory = Path(temp)
        path = None
        digest = None
        if media:
            try:
                path = directory / check_name(name)
                await download(client, token, media, path)
                if rules:
                    with path.open('rb') as stream:
                        digest = hashlib.file_digest(stream,'sha256').hexdigest()
                if private and msg.get('voice') and not msg.get('forward_origin'):
                    from .voice_notes import transcribe
                    text = await transcribe(path)
                    if not text:
                        return await send('Ovozli xabardagi gap aniqlanmadi.')
                    return await respond(text, voice=True)
                if private:
                    if text and not msg.get('forward_origin'):
                        return await respond(text, path)
                    await import_path(path, uri=uri, caption=text)
                    return await send(f'«{name}» xotiraga qo‘shildi.')
                parts = await read_file(path)
                extracted = '\n'.join(value for _, value in parts)
                text = '\n'.join(part for part in (text, extracted) if part)
            except (ValueError, OSError, KeyError, BadZipFile, ParseError) as error:
                if private:
                    return await send('Fayl qo‘shilmadi. ' + scrub(str(error))[:260])
                if rules:
                    text = '⚠ Fayl o‘qilmadi. ' + text
        if (group and media and text and not text.startswith('⚠') and msg.get('from',{}).get('id') == owner
                and state.get('bot_id') and (rules or key in state.get('group_titles',{}))):
            await asyncio.to_thread(Knowledge().add_text,name,text,kind='file',trust='document',
                                    uri=f"telegram-media:{chat_id}:{msg['message_id']}")
        if rules and (media or text):
            store.capture(rules,msg['message_id'],datetime.fromtimestamp(msg['date'],timezone.utc),text,digest)
        if not text or (group and key not in monitored):
            return
        if private:
            return await respond(text[:8000], fallback='AI javobi olinmadi. Yordamchi sozlamalarini tekshiring.')

        matched = matched_topics(text, monitored[key])
        if not matched:
            return
        title = scrub(chat.get('title') or 'Telegram guruhi')[:160]
        safe_text = scrub(text)
        hit = safe_text.casefold().find(matched[0].casefold())
        start = max(0, hit - 200)
        detail = ('…' if start else '') + safe_text[start:start+3300]
        image = await preview(client, token, thumb, (path, media['file_id']) if path and path.exists() else None, directory)
        link = (f'https://t.me/c/{key[4:]}/{msg["message_id"]}' if key.startswith('-100') else '')
        at = datetime.fromtimestamp(msg['date'], timezone.utc).isoformat()
        Signals().add({'id': uri, 'kind': 'telegram', 'at': at, 'title': title, 'detail': detail,
                       'source': 'Telegram', 'topic': matched[0], 'matches': matched, 'priority': True,
                       'url': link, 'image': image})
        return await send(f"Muhim signal · {title}\nMavzu: {', '.join(matched)}\n\n{detail[:2800]}"
                          + (f'\n\n{link}' if link else ''))


async def serve(caught_up):
    from .hermes_tasks import run_task

    state = record()
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '')
    if not state.get('chat_id') or not token:
        raise SystemExit('Telegram botni sozlash oynasida bog‘lang.')
    from .telegram_bot_messages import BotMessages, UPDATES
    archive = BotMessages()
    failures = 0
    while True:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=34)) as client:
                updates = await call(client, token, 'getUpdates', offset=state['offset'],
                                     timeout=25 if caught_up.is_set() else 0, allowed_updates=list(UPDATES))
                archive.capture(state.get('bot_id') or int(token.split(':',1)[0]), updates)
                if updates:
                    caught_up.clear()
                failures = 0
                for item in updates:
                    msg = item.get('message',{})
                    owner_command = (msg.get('chat',{}).get('type')=='private' or
                                     msg.get('from',{}).get('id')==state['chat_id'])
                    if owner_command:
                        # An interrupted owner task may have already changed an external system.
                        state['offset'] = item['update_id']+1
                        private_json(STATE_FILE,state)
                    if msg:
                        try:
                            await handle_message(client,token,state,msg,run_task)
                        except (ValueError,OSError):
                            if not owner_command:
                                raise
                    if not owner_command:
                        # Input for a rule is durable and deduplicated before confirming the update.
                        state['offset'] = item['update_id']+1
                        private_json(STATE_FILE,state)
                if len(updates)<100:
                    caught_up.set()
        except (OSError, ValueError):
            failures += 1
            await asyncio.sleep(min(30, failures * 3))


def main():
    import psutil
    with FileLock(str(STATE / 'telegram-bot.lock'), timeout=0):
        private_json(PID_FILE, {'pid':os.getpid(), 'created':psutil.Process().create_time()})
        try:
            asyncio.run(serve_with_memory())
        finally:
            PID_FILE.unlink(missing_ok=True)


async def serve_with_memory():
    from .desktop_rpc import scheduler_snapshot
    from .hermes_tasks import memory_worker
    from .voice_common import CONFIG
    worker = asyncio.create_task(memory_worker(lambda: scheduler_snapshot().get('paused', False))) \
        if CONFIG.get('learning_enabled', True) else None
    from .workflows import Workflows, worker as rule_worker
    state = record()
    async def send(chat, text):
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as client:
            for start in range(0,len(text),3500):
                await call(client,os.environ['TELEGRAM_BOT_TOKEN'],'sendMessage',
                           chat_id=chat or state['chat_id'],text=text[start:start+3500])
    caught_up = asyncio.Event()
    rules = asyncio.create_task(rule_worker(Workflows(),f"bot:{state.get('bot_id')}",send,
                                    lambda: scheduler_snapshot().get('paused',False), caught_up.is_set))
    try:
        await serve(caught_up)
    finally:
        rules.cancel()
        await asyncio.gather(rules,return_exceptions=True)
        if worker:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)


def stop():
    import json
    import psutil
    if not PID_FILE.exists():
        return
    state = json.loads(PID_FILE.read_text(encoding='utf-8'))
    try:
        process = psutil.Process(state['pid'])
        if process.create_time() != state['created'] or process.cmdline()[-3:] != [
            '-m', 'personal_agent.cli', 'telegram-bot'
        ]:
            return
        process.terminate()
        process.wait(10)
    except psutil.NoSuchProcess:
        pass
