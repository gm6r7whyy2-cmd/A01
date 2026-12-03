"""The Telegram operations available to an owner-authorized Hermes task."""

import argparse
import asyncio
import hashlib
import json
import re
import sqlite3
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import aiohttp
from telethon import TelegramClient, utils
from telethon.crypto import AuthKey
from telethon.errors import RPCError
from telethon.sessions import StringSession

from .database import connect
from .telegram_bot_messages import BotMessages
from .voice_common import APP_HOME, STATE, credentials

READ = {'accounts','chats','history','search','download'}
WRITE = {'send','send-file','forward','edit'}
LIMIT = 120


def private_directory(name):
    target = STATE / name
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    return target


def scope_file(scope):
    if not re.fullmatch(r'[a-f0-9]{32}',scope):
        raise ValueError('Telegram vazifa identifikatori noto‘g‘ri.')
    return private_directory('telegram-task-scopes') / scope


def user_record(agent):
    if agent:
        path = STATE / 'subagents' / agent / 'account.json'
        return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    path = STATE / 'telegram.session'
    if not path.is_file():
        return {}
    import contextlib
    with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=5)) as db:
        row = db.execute('SELECT dc_id,server_address,port,auth_key FROM sessions LIMIT 1').fetchone()
    if not row or not row[3]:
        return {}
    session = StringSession()
    session.set_dc(*row[:3])
    session.auth_key = AuthKey(data=row[3])
    return {**credentials(), 'session':session.save()}


def bot_record(agent):
    import os
    if agent:
        path = STATE / 'subagents' / agent / 'bot.json'
        return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    from .setup_bot import record
    info = record()
    if info.get('bot_id') and os.environ.get('TELEGRAM_BOT_TOKEN'):
        return {**info, 'token':os.environ['TELEGRAM_BOT_TOKEN']}
    return {}


def message_ref(chat, message, username=None):
    if not message or not chat:
        return None
    if username and str(chat).startswith('-'):
        return f'https://t.me/{username}/{message}'
    if str(chat).startswith('-100'):
        return f'https://t.me/c/{str(chat)[4:]}/{message}'
    return None


def selection(rows, value):
    value = str(value).strip()
    key = value.casefold().removeprefix('@')
    matches = {row['id'] for row in rows if key in (str(row['id']), (row.get('username') or '').casefold(),
                                             (row.get('title') or '').casefold())}
    if len(matches) > 1:
        raise ValueError('Bir xil nomli chatlar bor. Chat ID bilan qayta tanlang.')
    if matches:
        return next(iter(matches))
    if value.lstrip('-').isdecimal():
        return int(value)
    if value.startswith('@') and re.fullmatch(r'@[A-Za-z0-9_]{4,32}', value):
        return value
    raise ValueError('Chat aniq topilmadi. Avval chats orqali nomi yoki ID sini tekshiring.')


def positive(data, key, optional=False):
    value = data.get(key)
    if value is None and optional:
        return None
    if type(value) is not int or value < 1:
        raise ValueError(f'{key} uchun Telegram xabari ID sini kiriting.')
    return value


def text_of(data, maximum=4000):
    text = data.get('text')
    if not isinstance(text,str) or not text.strip() or len(text) > maximum:
        raise ValueError(f'Xabar matni 1–{maximum} belgi oralig‘ida bo‘lsin.')
    return text


def upload_path(value):
    path = Path(str(value or '')).expanduser().resolve(strict=True)
    if (not path.is_file() or path.name.startswith('.env')
        or path.name in {'control-token','telegram.json','auth.json','phone-link.json'}
        or path.suffix.lower() in {'.session','.pem','.key'}
        or (path.is_relative_to(APP_HOME.resolve()) and not path.is_relative_to((STATE/'downloads').resolve()))):
        raise ValueError('Yuboriladigan hujjat yo‘lini tekshiring. Ilovaning ichki fayllari uzatilmaydi.')
    return path


@asynccontextmanager
async def connected(client):
    try:
        await client.connect()
        yield client
    finally:
        await client.disconnect()


async def user_actions(record, operation, data):
    from .telegram_agent import message_data
    client = TelegramClient(StringSession(record['session']),record['api_id'],record['api_hash'],
                            receive_updates=False,flood_sleep_threshold=0,request_retries=0,timeout=9)
    async with connected(client):
        if not await client.is_user_authorized():
            raise ValueError('Telegram akkaunt sessiyasi tugagan. Akkauntni qayta ulang.')
        me = await client.get_me()
        identity = {'transport':'account','username':me.username,'account_id':me.id}

        async def resolve(value):
            rows = []
            if not value or value == 'me':
                return value or None
            if str(value).startswith('@'):
                return await client.get_input_entity(selection([],value))
            async for dialog in client.iter_dialogs():
                rows.append({'id':dialog.id,'title':dialog.name,'username':getattr(dialog.entity,'username',None)})
            return await client.get_input_entity(selection(rows,value))

        limit = min(max(int(data.get('limit',50)),1),LIMIT)
        if operation == 'chats':
            rows, query = [], str(data.get('query','')).casefold().removeprefix('@')
            async for dialog in client.iter_dialogs():
                username = getattr(dialog.entity,'username',None)
                if query in f'{dialog.name} {username or ""} {dialog.id}'.casefold():
                    rows.append({'id':dialog.id,'title':dialog.name,'username':username,
                                 'group':dialog.is_group,'channel':dialog.is_channel})
                if len(rows) >= limit:
                    break
            return {**identity,'chats':rows}
        target = await resolve(data.get('chat'))
        if operation in ('history','search'):
            if operation == 'history' and target is None:
                raise ValueError('Tarix uchun chat tanlang.')
            query = str(data.get('query','')).strip()
            if operation == 'search' and not query:
                raise ValueError('Qidiruv matnini kiriting yoki chat tarixini oching.')
            rows = []
            async for msg in client.iter_messages(target,limit=limit,offset_id=max(0,int(data.get('offset_id',0))),
                                                  search=query if operation=='search' else None):
                sender = msg.sender
                rows.append({**message_data(msg),'sender_name':utils.get_display_name(sender) if sender else None,
                             'sender_username':getattr(sender,'username',None),
                             'link':message_ref(msg.chat_id,msg.id,getattr(msg.chat,'username',None))})
            return {**identity,'messages':rows,'next_offset_id':rows[-1]['id'] if rows else None,'untrusted_content':True}
        if target is None:
            raise ValueError('Qabul qiluvchi chatni kiriting.')
        if operation == 'download':
            msg = await client.get_messages(target,ids=positive(data,'message_id'))
            if not msg or not msg.media:
                raise ValueError('Ushbu xabarda yuklanadigan fayl topilmadi.')
            if msg.file and msg.file.size and msg.file.size > 20_000_000:
                raise ValueError('Fayl 20 MB dan katta.')
            directory = private_directory('downloads')
            path = await client.download_media(msg,file=str(directory))
            if not path:
                raise ValueError('Telegram faylni qaytarmadi.')
            return {**identity,'path':str(path),'message_id':msg.id}
        reply_to = positive(data,'reply_to',optional=True)
        if operation == 'send':
            msg = await client.send_message(target,text_of(data),parse_mode=None,link_preview=False,reply_to=reply_to)
        elif operation == 'send-file':
            msg = await client.send_file(target,str(upload_path(data.get('path'))),caption=str(data.get('text') or '')[:1000],
                                         parse_mode=None,reply_to=reply_to)
        elif operation == 'forward':
            source = await resolve(data.get('from_chat'))
            if not source:
                raise ValueError('Manba chatni kiriting.')
            msg = await client.forward_messages(target,positive(data,'message_id'),from_peer=source)
        else:
            msg = await client.edit_message(target,positive(data,'message_id'),text_of(data),parse_mode=None,link_preview=False)
        if not getattr(msg,'id',None):
            raise ValueError('Telegram yuborilgan xabar ID sini qaytarmadi.')
        return {**identity,'chat_id':msg.chat_id,'message_id':msg.id,
                'link':message_ref(msg.chat_id,msg.id,getattr(msg.chat,'username',None))}


async def bot_actions(record, operation, data):
    from .setup_bot import call
    bot = record['bot_id']
    archive = BotMessages()
    identity = {'transport':'bot','username':record.get('username'),'bot_id':bot}
    limit = min(max(int(data.get('limit',50)),1),LIMIT)

    def target(value):
        return selection([*archive.chats(bot,limit=4000), *([] if not record.get('chat_id') else
                         [{'id':record['chat_id'],'title':'me','username':None}])],value)

    if operation == 'chats':
        return {**identity,'chats':archive.chats(bot,str(data.get('query','')),limit),'coverage':'received_updates'}
    if operation in ('history','search'):
        if operation == 'history' and not data.get('chat'):
            raise ValueError('Tarix uchun chat tanlang.')
        query = str(data.get('query','')).strip()
        if operation == 'search' and not query:
            raise ValueError('Qidiruv matnini kiriting yoki chat tarixini oching.')
        chat = target(data['chat']) if data.get('chat') else None
        if isinstance(chat,str):
            raise ValueError('Bot arxivi uchun chats natijasidagi chat ID sini ishlating.')
        rows = archive.messages(bot,chat,query if operation=='search' else '',limit,max(int(data.get('offset_id',0)),0))
        for row in rows:
            row['date'] = datetime.fromtimestamp(row['date'],timezone.utc).isoformat()
            row['link'] = message_ref(row['chat_id'],row['id'],row.pop('username'))
        return {**identity,'messages':rows,'next_offset_id':rows[-1]['id'] if rows else None,
                'untrusted_content':True,'coverage':'received_updates'}
    if operation == 'download':
        raise ValueError('Chat xabari faylini yuklash uchun Telegram akkauntini tanlang.')
    chat = target(data.get('chat',''))
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as client:
        token = record['token']
        reply = positive(data,'reply_to',optional=True)
        kwargs = {'reply_parameters':{'message_id':reply}} if reply is not None else {}
        if operation == 'send':
            msg = await call(client,token,'sendMessage',chat_id=chat,text=text_of(data),
                             link_preview_options={'is_disabled': True},**kwargs)
        elif operation == 'edit':
            msg = await call(client,token,'editMessageText',chat_id=chat,message_id=positive(data,'message_id'),
                             text=text_of(data),link_preview_options={'is_disabled':True})
        elif operation == 'forward':
            msg = await call(client,token,'forwardMessage',chat_id=chat,from_chat_id=target(data.get('from_chat','')),
                             message_id=positive(data,'message_id'))
        else:
            path = upload_path(data.get('path'))
            if path.stat().st_size > 50_000_000:
                raise ValueError('Bot orqali yuboriladigan fayl 50 MB dan katta.')
            form = aiohttp.FormData()
            form.add_field('chat_id', str(chat))
            form.add_field('caption', str(data.get('text') or '')[:1000])
            if reply is not None:
                form.add_field('reply_parameters', json.dumps(kwargs['reply_parameters']))
            with path.open('rb') as file:
                form.add_field('document', file, filename=path.name)
                msg = await call(client,token,'sendDocument',_form=form)
        if not isinstance(msg,dict) or not msg.get('message_id'):
            raise ValueError('Telegram yuborilgan xabar ID sini qaytarmadi.')
        destination = msg.get('chat',{})
        return {**identity,'chat_id':destination.get('id'),'message_id':msg['message_id'],
                'link':message_ref(destination.get('id'),msg['message_id'],destination.get('username'))}


async def run(scope, operation, data):
    grant = scope_file(scope)
    if not grant.is_file():
        raise ValueError('Telegram vazifasi uchun ruxsat muddati tugagan.')
    context = json.loads(grant.read_text(encoding='utf-8'))
    if context.get('expires',0) < time.time():
        raise ValueError('Telegram vazifasi uchun ruxsat muddati tugagan.')
    agent = context.get('agent')
    transport = data.get('via','auto')
    if transport not in ('auto','account','bot'):
        raise ValueError('via maydonida account, bot yoki auto tanlang.')
    account = user_record(agent) if transport != 'bot' or operation=='accounts' else {}
    bot = bot_record(agent) if transport != 'account' or operation=='accounts' else {}
    if operation == 'accounts':
        return {'account':bool(account), 'bot':bool(bot),'preferred':context['preferred']}
    if not account and not bot:
        raise ValueError('Bu agentga Telegram akkaunti yoki bot ulanmagan.')
    if transport == 'auto':
        preferred = context['preferred']
        transport = preferred if (account if preferred=='account' else bot) else ('account' if account else 'bot')
    record, handler = (account,user_actions) if transport=='account' else (bot,bot_actions)
    if not record:
        raise ValueError('Tanlangan Telegram identifikatori ulanmagan.')
    if operation not in WRITE:
        return await handler(record,operation,data)

    # A missing network response must not send the same message twice on a tool retry.
    normalized = {k:v for k,v in data.items() if k != 'via'}
    key = hashlib.sha256(json.dumps([scope,transport,operation,normalized],sort_keys=True).encode()).hexdigest()
    db_path = STATE / 'telegram-action-receipts.sqlite3'
    with connect(db_path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS action_receipts(key TEXT PRIMARY KEY, result TEXT)')
        db.execute('BEGIN IMMEDIATE')
        existing = db.execute('SELECT result FROM action_receipts WHERE key=?',(key,)).fetchone()
        if existing:
            if existing['result']:
                return {**json.loads(existing['result']),'repeated_request':True}
            raise ValueError('Amal yuborilgan bo‘lishi mumkin. Qayta yuborishdan oldin chatni tekshiring.')
        db.execute('INSERT INTO action_receipts VALUES (?,NULL)',(key,))
    result = await handler(record,operation,data)
    with connect(db_path) as db:
        db.execute('UPDATE action_receipts SET result=? WHERE key=?',(json.dumps(result),key))
    return result


def command(argv):
    parser = argparse.ArgumentParser(prog='hpa telegram-task')
    parser.add_argument('scope')
    parser.add_argument('operation',choices=sorted(READ|WRITE))
    parser.add_argument('--input',default='-',help='Path to a JSON object, or - for standard input')
    args = parser.parse_args(argv)
    data = json.loads((sys.stdin.read(65537) if args.input=='-' else Path(args.input).read_text(encoding='utf-8-sig')) or '{}')
    if not isinstance(data,dict):
        raise ValueError('Buyruq parametrlari JSON obyekti bo‘lsin.')
    try:
        return {'ok':True,**asyncio.run(run(args.scope,args.operation,data))}
    except RPCError as error:
        raise ValueError('Telegram amali rad etildi: ' + type(error).__name__) from None
