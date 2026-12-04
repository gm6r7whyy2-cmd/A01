"""Deliver verified task files to the configured Telegram owner."""
import logging

import aiohttp
from telethon.errors import FloodWaitError

from .office import export_path
from .setup_bot import owner_chat, record, send_document
from .voice_common import configured_secret

LOG = logging.getLogger(__name__)


async def deliver_to_owner(files, account_send=None, *, account_fallback=False):
    if not files:
        return []
    bot = record()
    token = configured_secret('TELEGRAM_BOT_TOKEN')
    chat = owner_chat(bot)
    bot_available = bool(bot.get('bot_id') and token and chat)
    if account_fallback and not bot_available and chat:
        from .telegram_task_tools import user_actions, user_record
        account = user_record(None)
        if account:
            async def upload(path):
                receipt = await user_actions(account, 'send-file', {'chat': chat, 'path': str(path)})
                return receipt['message_id']
            account_send = upload
    delivered = []
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=90)) as client:
        for file in files:
            receipt = dict(file, telegram='unconfirmed')
            try:
                path = export_path(file['path'])
                if account_send:
                    try:
                        message_id = await account_send(path)
                        if not message_id:
                            raise ValueError('Missing Telegram message ID')
                        receipt.update(telegram='account', message_id=message_id)
                    except FloodWaitError:
                        # Telegram rejected this attempt, so a bot send will not duplicate it.
                        if not bot_available:
                            raise
                if receipt['telegram'] == 'unconfirmed' and bot_available:
                    message_id = await send_document(client, token, chat, path)
                    receipt.update(telegram='bot', message_id=message_id)
            except Exception as error:
                LOG.warning('Task file delivery unconfirmed: %s', type(error).__name__)
            delivered.append(receipt)
    return delivered
