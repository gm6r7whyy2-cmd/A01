"""Searchable copies of messages actually delivered to each configured Telegram bot."""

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

    def capture(self, bot, updates):
        rows = []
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
        if rows:
            with connect(self.path) as db:
                db.executemany('INSERT OR REPLACE INTO bot_messages VALUES (?,?,?,?,?,?,?,?,?,?,?)',rows)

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
            rows = db.execute('''SELECT message AS id,chat AS chat_id,date,username,kind,author AS sender_id,
                author_name AS sender_name,author_username AS sender_username,body AS text FROM bot_messages
                WHERE bot=? AND (? IS NULL OR chat=?) AND (?=0 OR message<?)
                AND (?='' OR instr(casefold(body),casefold(?))>0) ORDER BY date DESC,message DESC LIMIT ?''',
                (bot,chat,chat,offset,offset,query,query,limit)).fetchall()
        return [dict(row) for row in rows]
