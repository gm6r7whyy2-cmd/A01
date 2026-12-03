"""Owner-only Telegram channels for individual subagents."""

import asyncio
import json
import os
import re
import secrets
import threading
import time

import aiohttp
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.sessions import StringSession
from telethon.tl.types import InputPeerUser, User

from .agent_workbench import agents, delegate, find_agent
from .desktop_tasks import DesktopTasks
from .setup_bot import call
from .telegram_bot_messages import BotMessages, UPDATES
from .voice_notes import speech_chunks
from .setup_wizard import private_json
from .voice_common import CONFIG, STATE


def matches_command(text):
    command, _, content = text.strip().partition(' ')
    return content.strip() if command == '/agent' else ''


class SubagentTelegram:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        self.pending = {}
        self.workers = {}
        self.errors = {}
        self.lock = asyncio.Lock()

    def directory(self, agent_id):
        return STATE / 'subagents' / agent_id

    def read(self, agent_id, kind):
        path = self.directory(agent_id) / (kind + '.json')
        return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}

    def save(self, agent_id, kind, record):
        folder = self.directory(agent_id)
        folder.mkdir(parents=True, exist_ok=True)
        private_json(folder / (kind + '.json'), record)

    def submit(self, operation, args=None):
        future = asyncio.run_coroutine_threadsafe(self.action(operation, args or {}), self.loop)
        try:
            return future.result(55)
        except TimeoutError:
            future.cancel()
            raise ValueError('Telegram vaqtida javob bermadi.') from None

    def close(self):
        async def stop():
            for task in self.workers.values():
                task.cancel()
            await asyncio.gather(*self.workers.values(), return_exceptions=True)
        future = asyncio.run_coroutine_threadsafe(stop(), self.loop)
        try:
            future.result(6)
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join(4)
            if not self.thread.is_alive():
                self.loop.close()

    def start(self, agent_id, kind):
        key = (agent_id, kind)
        previous = self.workers.get(key)
        if previous and not previous.done():
            return
        if self.read(agent_id, kind):
            worker = self.bot_worker if kind == 'bot' else self.account_worker
            self.workers[key] = asyncio.create_task(worker(agent_id))

    async def action(self, operation, args):
        async with self.lock:
            return await self._action(operation, args)

    async def _action(self, operation, args):
        if operation == 'restore':
            for agent in agents():
                for kind in ('bot', 'account'):
                    self.start(agent['id'], kind)
            return {}
        agent_id = find_agent(args.get('id'))['id']
        if operation == 'status':
            return {kind: {'username': record.get('username'), 'connected': bool(record),
                           'owner':record.get('owner_username'),'error': self.errors.get((agent_id, kind), '')}
                    for kind in ('bot', 'account') if (record := self.read(agent_id, kind))}
        if operation == 'disconnect':
            kind = args.get('kind')
            if kind not in ('bot','account'):
                raise ValueError('Telegram ulanish turini tanlang.')
            task = self.workers.pop((agent_id, kind), None)
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            self.pending.pop((agent_id,kind), None)
            (self.directory(agent_id) / (kind + '.json')).unlink(missing_ok=True)
            return {}
        if operation.startswith('bot-'):
            return await self.bot_action(agent_id, operation, args)
        if operation.startswith('account-'):
            return await self.account_action(agent_id, operation, args)
        raise ValueError('Telegram amali topilmadi.')

    async def bot_action(self, agent_id, operation, args):
        key = (agent_id,'bot')
        if self.read(*key):
            raise ValueError('Yangi bot ulashdan oldin avvalgi botni uzing.')
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as client:
            if operation == 'bot-prepare':
                token = str(args.get('token') or '').strip()
                if token and token == os.environ.get('TELEGRAM_BOT_TOKEN'):
                    raise ValueError('Jarvis botidan boshqa, alohida bot tokenini kiriting.')
                bot = await call(client, token, 'getMe')
                if any(self.read(agent['id'],'bot').get('bot_id') == bot['id'] for agent in agents()):
                    raise ValueError('Bu bot boshqa subagentga ulangan.')
                if (await call(client, token, 'getWebhookInfo')).get('url'):
                    raise ValueError('Ushbu botda webhook faol.')
                code = secrets.token_urlsafe(24)
                self.pending[key] = {'token':token,'username':bot['username'],'bot_id':bot['id'],
                                     'code':code,'expires':time.monotonic()+300,'offset':0}
                return {'username':bot['username'], 'link':f'https://t.me/{bot["username"]}?start={code}'}
            pending = self.pending.get(key)
            if operation != 'bot-pair' or not pending or pending['expires'] < time.monotonic():
                self.pending.pop(key, None)
                raise ValueError('BotFather tokeni bilan yangi ulanish boshlang.')
            for item in await call(client, pending['token'], 'getUpdates', timeout=4,
                                   offset=pending['offset'], allowed_updates=['message']):
                msg = item.get('message', {})
                chat = msg.get('chat', {})
                pending['offset'] = item['update_id'] + 1
                if chat.get('type') != 'private' or msg.get('text') != '/start ' + pending['code']:
                    continue
                if any(self.read(agent['id'],'bot').get('bot_id') == pending['bot_id'] for agent in agents()):
                    raise ValueError('Bu bot boshqa subagentga ulangan.')
                record = {field:pending[field] for field in ('token','username','bot_id','offset')}
                record['chat_id'] = chat['id']
                self.save(*key, record)
                self.pending.pop(key)
                self.start(*key)
                return {'paired':True, 'username':record['username']}
        return {'paired':False}

    @staticmethod
    def client(record):
        return TelegramClient(StringSession(record.get('session','')), record['api_id'], record['api_hash'],
                              timeout=8, connection_retries=1, request_retries=1)

    async def account_action(self, agent_id, operation, args):
        key = (agent_id,'account')
        if self.read(*key):
            raise ValueError('Yangi akkaunt ulashdan oldin avvalgi akkauntni uzing.')
        if operation == 'account-start':
            api_hash = str(args.get('api_hash') or '').strip()
            phone = str(args.get('phone') or '').replace(' ','')
            api_id = str(args.get('api_id') or '').strip()
            if not re.fullmatch(r'[0-9a-fA-F]{32}',api_hash) or not re.fullmatch(r'\+[0-9]{7,15}',phone) or not api_id.isdecimal():
                raise ValueError('API ID, API Hash va xalqaro telefon raqamini tekshiring.')
            owner = str(args.get('owner') or '').strip().removeprefix('@')
            if owner and not re.fullmatch(r'[A-Za-z0-9_]{4,32}',owner):
                raise ValueError('Egasi uchun Telegram username kiriting.')
            record = {'api_id':int(api_id), 'api_hash':api_hash, 'owner_username':owner}
            client = self.client(record)
            try:
                await client.connect()
                sent = await client.send_code_request(phone)
                self.pending[key] = {**record,'session':client.session.save(),'phone':phone,
                                     'hash':sent.phone_code_hash,'expires':time.monotonic()+300}
            finally:
                await client.disconnect()
            return {'step':'code'}
        pending = self.pending.get(key)
        if operation != 'account-verify' or not pending or pending['expires'] < time.monotonic():
            self.pending.pop(key,None)
            raise ValueError('Telegramga yangi tasdiqlash kodi yuboring.')
        client = self.client(pending)
        try:
            await client.connect()
            try:
                if pending.get('password'):
                    await client.sign_in(password=str(args.get('password') or ''))
                else:
                    await client.sign_in(pending['phone'], code=str(args.get('code') or '').strip(),
                                         phone_code_hash=pending['hash'])
            except SessionPasswordNeededError:
                pending.update(password=True, session=client.session.save())
                return {'step':'password'}
            me = await client.get_me()
            if me.id == CONFIG.get('agent_id') or any(
                self.read(agent['id'],'account').get('user_id') == me.id for agent in agents()
            ):
                raise ValueError('Bu Telegram akkaunti boshqa agentga ulangan.')
            record = {field:pending[field] for field in ('api_id','api_hash','owner_username')}
            chat = 'me'
            if pending['owner_username']:
                owner = await client.get_entity('@' + pending['owner_username'])
                if not isinstance(owner,User) or owner.bot or owner.id == me.id or owner.access_hash is None:
                    raise ValueError('Egasi sifatida boshqa shaxsiy Telegram akkauntining username’ini kiriting.')
                record.update(owner_id=owner.id,owner_access_hash=owner.access_hash)
                chat = InputPeerUser(owner.id,owner.access_hash)
            messages = await client.get_messages(chat, limit=1)
            record.update(user_id=me.id, username=me.username or me.first_name or str(me.id),
                          session=client.session.save(), offset=messages[0].id if messages else 0)
            self.save(*key, record)
            self.pending.pop(key)
            self.start(*key)
            return {'step':'connected'}
        finally:
            await client.disconnect()

    @staticmethod
    async def answer(agent_id, text, channel, identity, message_id):
        result = await asyncio.to_thread(delegate, {'id':agent_id,'text':text[:4000]},
                                         channel=channel,source=f'{agent_id}:{channel}:{identity}:{message_id}')
        job = result['job']
        done = await asyncio.to_thread(DesktopTasks().execute, job['id'])
        return (done or {}).get('result') or (done or {}).get('error') or 'Vazifa yakunlanmadi.'

    async def bot_worker(self, agent_id):
        key = (agent_id,'bot')
        record = self.read(*key)
        archive = BotMessages()
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=23)) as client:
            while True:
                try:
                    items = await call(client,record['token'],'getUpdates',timeout=15,offset=record['offset'],
                                       allowed_updates=list(UPDATES))
                    archive.capture(record['bot_id'],items)
                    self.errors.pop(key,None)
                    for item in items:
                        msg = item.get('message',{})
                        chat = msg.get('chat',{})
                        text = str(msg.get('text') or '').strip()
                        sender = msg.get('from',{}).get('id')
                        owner = sender == record['chat_id'] and not msg.get('forward_origin')
                        private = chat.get('type') == 'private' and chat.get('id') == record['chat_id']
                        if chat.get('type') in ('group','supergroup'):
                            command, _, body = text.partition(' ')
                            commands = ('/agent','/agent@'+record.get('username','').casefold())
                            text = (f"Telegram guruh ID {chat['id']}. Egasi topshirig‘i: {body.strip()}"
                                    if command.casefold() in commands and body.strip() else '')
                        if owner and (private or chat.get('type') in ('group','supergroup')) and text and not text.startswith('/start'):
                            reply = await self.answer(agent_id,text,'telegram-bot',record['bot_id'],item['update_id'])
                            for part in speech_chunks(reply):
                                await call(client,record['token'],'sendMessage',chat_id=record['chat_id'],text=part)
                        record['offset'] = item['update_id']+1
                        self.save(*key,record)
                except Exception:
                    self.errors[key] = 'Bot ulanishini tekshiring.'
                    await asyncio.sleep(5)

    async def account_worker(self, agent_id):
        key = (agent_id,'account')
        record = self.read(*key)
        while True:
            client = self.client(record)
            try:
                await client.connect()
                if not await client.is_user_authorized():
                    self.errors[key] = 'Telegram sessiyasi tugadi. Akkauntni qayta ulang.'
                    return
                owner_id = record.get('owner_id')
                chat = InputPeerUser(owner_id,record['owner_access_hash']) if owner_id else 'me'
                while True:
                    messages = await client.get_messages(chat,min_id=record['offset'],reverse=True,limit=25)
                    self.errors.pop(key,None)
                    for message in messages:
                        text = matches_command(message.raw_text or '')
                        if text and (not owner_id or message.sender_id == owner_id):
                            reply = await self.answer(agent_id,text,'telegram-account',record['user_id'],message.id)
                            for part in speech_chunks(reply):
                                await client.send_message(chat,'Javob · ' + part,parse_mode=None,reply_to=message.id)
                        record['offset'] = message.id
                        self.save(*key,record)
                    await asyncio.sleep(4)
            except Exception:
                self.errors[key] = 'Akkaunt ulanishini tekshiring.'
                await asyncio.sleep(5)
            finally:
                await client.disconnect()
