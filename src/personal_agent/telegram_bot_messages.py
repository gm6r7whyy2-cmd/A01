"""Searchable copies of messages actually delivered to each configured Telegram bot."""

import json

from .database import connect
from .voice_common import STATE

UPDATES = ('message', 'edited_message', 'channel_post', 'edited_channel_post')


class BotMessages:
    def __init__(self):
        self.path = STATE / 'telegram-bot-messages.sqlite3'
        with connect(self.path) as db:
            db.execute('''CREATE TABLE IF NOT EXISTS bot_messages(
                bot INTEGER, chat INTEGER, message INTEGER, date INTEGER, title TEXT, username TEXT,
                kind TEXT, author INTEGER, author_name TEXT, author_username TEXT, body TEXT,
                PRIMARY KEY(bot,chat,message))''')
            db.execute('CREATE INDEX IF NOT EXISTS bot_messages_date ON bot_messages(bot,chat,date DESC)')
            db.execute('''CREATE TABLE IF NOT EXISTS bot_attachments(
                bot INTEGER, chat INTEGER, message INTEGER, media TEXT, name TEXT, kind TEXT,
                PRIMARY KEY(bot,chat,message))''')
            db.execute('''CREATE TABLE IF NOT EXISTS bot_owner_updates(
                bot INTEGER, update_id INTEGER, payload TEXT,
                PRIMARY KEY(bot,update_id))''')

    def queue_owner(self, bot, update):
        with connect(self.path) as db:
            db.execute('INSERT OR IGNORE INTO bot_owner_updates VALUES (?,?,?)',
                       (bot, update['update_id'], json.dumps(update['message'], ensure_ascii=False)))

    def take_owner(self, bot):
        with connect(self.path) as db:
            # Claim before invoking tools that can change an external system.
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('''SELECT update_id,payload FROM bot_owner_updates
                WHERE bot=? AND payload IS NOT NULL ORDER BY update_id LIMIT 1''', (bot,)).fetchone()
            if row:
                db.execute('UPDATE bot_owner_updates SET payload=NULL WHERE bot=? AND update_id=?',
                           (bot, row['update_id']))
        return json.loads(row['payload']) if row else None

    def prune_owner(self, bot, next_offset):
        with connect(self.path) as db:
            db.execute('DELETE FROM bot_owner_updates WHERE bot=? AND payload IS NULL AND update_id<?',
                       (bot, next_offset))

    def capture(self, bot, updates):
        from .setup_bot import attachment

        rows = []
        attachments = []
        for update in updates:
            for kind in UPDATES:
                message = update.get(kind)
                if not message:
                    continue
                chat, author = message.get('chat', {}), message.get('from') or message.get('sender_chat') or {}
                if 'id' not in chat or 'message_id' not in message:
                    continue
                name = lambda item: item.get('title') or ' '.join(filter(None,(item.get('first_name'), item.get('last_name'))))
                rows.append((bot,chat['id'],message['message_id'],message.get('date',0),name(chat),chat.get('username'),
                             chat.get('type'),author.get('id'),name(author),author.get('username'),
                             message.get('text') or message.get('caption') or ''))
                media, filename, _ = attachment(message)
                kind = next((key for key in ('voice','video_note','video','audio','photo','animation','document')
                             if message.get(key)), None)
                attachments.append((bot, chat['id'], message['message_id'], json.dumps(media) if media else None,
                                    filename, kind))
        if rows:
            with connect(self.path) as db:
                db.executemany('INSERT OR REPLACE INTO bot_messages VALUES (?,?,?,?,?,?,?,?,?,?,?)',rows)
                db.executemany('INSERT OR REPLACE INTO bot_attachments VALUES (?,?,?,?,?,?)',attachments)

    def media(self, bot, chat, message):
        with connect(self.path) as db:
            row = db.execute('''SELECT media,name,bot_attachments.kind,date,username FROM bot_attachments
                                JOIN bot_messages USING(bot,chat,message)
                                WHERE bot=? AND chat=? AND message=?''', (bot, chat, message)).fetchone()
        if not row or not row['media']:
            return None
        return {**dict(row), 'media': json.loads(row['media'])}

    def chats(self, bot, query='', limit=100):
        with connect(self.path) as db:
            rows = db.execute('''SELECT chat AS id,title,username,kind FROM (
                SELECT chat,title,username,kind,ROW_NUMBER() OVER (PARTITION BY chat ORDER BY date DESC,message DESC) AS rank
                FROM bot_messages WHERE bot=?
            ) WHERE rank=1 ORDER BY title''',(bot,)).fetchall()
        query = query.casefold().removeprefix('@')
        return [dict(row) for row in rows if query in f"{row['title']} {row['username'] or ''} {row['id']}".casefold()][:limit]

    def messages(self, bot, chat, query='', limit=50, offset=0):
        with connect(self.path) as db:
            db.create_function('casefold',1,str.casefold)
            rows = db.execute('''SELECT message AS id,chat AS chat_id,date,username,bot_messages.kind,author AS sender_id,
                author_name AS sender_name,author_username AS sender_username,body AS text,
                bot_attachments.kind AS media,bot_attachments.name AS file_name FROM bot_messages
                LEFT JOIN bot_attachments USING(bot,chat,message)
                WHERE bot=? AND (? IS NULL OR chat=?) AND (?=0 OR message<?)
                AND (?='' OR instr(casefold(body),casefold(?))>0) ORDER BY date DESC,message DESC LIMIT ?''',
                (bot,chat,chat,offset,offset,query,query,limit)).fetchall()
        return [dict(row) for row in rows]
