"""Local persistent conversation history, independent of the evidence index."""
import json
import sqlite3
import time
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager

DB = Path(__file__).resolve().parents[2] / 'data' / 'conversations.db'

@contextmanager
def connection():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    try:
        c.execute('PRAGMA foreign_keys=ON')
        c.executescript('''CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY,title TEXT NOT NULL,updated REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY,chat_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE,question TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS turns_chat ON turns(chat_id,id);''')
        with c:
            yield c
    finally:
        c.close()

def create():
    ident = uuid4().hex
    with connection() as c:
        c.execute('INSERT INTO chats VALUES(?,?,?)',(ident,'New chat',time.time()))
    return ident

def list_chats():
    with connection() as c:
        return c.execute('SELECT id,title FROM chats ORDER BY updated DESC').fetchall()

def history(ident, limit=30):
    with connection() as c:
        rows=c.execute('SELECT id,question,payload FROM turns WHERE chat_id=? ORDER BY id DESC LIMIT ?', (ident,limit)).fetchall()
    return [(i,q,json.loads(p)) for i,q,p in reversed(rows)]

def short_title(question):
    words = question.split()
    title = " ".join(words[:8])
    return title[:60].rstrip() + ("…" if len(words)>8 or len(title)>60 else "")

def append(ident, question, payload):
    with connection() as c:
        c.execute('INSERT INTO turns(chat_id,question,payload) VALUES(?,?,?)',(ident,question,json.dumps(payload,ensure_ascii=False)))
        c.execute("UPDATE chats SET updated=?,title=CASE WHEN title='New chat' THEN ? ELSE title END WHERE id=?",(time.time(),short_title(question),ident))

def rename(ident,title):
    with connection() as c:
        c.execute('UPDATE chats SET title=? WHERE id=?',(title.strip()[:100] or 'New chat',ident))

def delete(ident):
    with connection() as c:
        c.execute('DELETE FROM chats WHERE id=?',(ident,))

def contextual_query(question, turns):
    if not turns: return question
    previous='\n'.join(q+'\nPrior answer: '+str(p.get('result',{}).get('answer',''))[:600] for _,q,p in turns[-3:])
    prefix='Resolve references using prior conversation as context only, never as evidence. Retrieve and verify evidence for the current question.\n'+previous[-2500:]+'\nCurrent question: '
    return prefix+question if len(prefix)+len(question)<=10000 else question

def research_settings(ident):
    with connection() as c:
        c.execute('CREATE TABLE IF NOT EXISTS chat_settings(chat_id TEXT PRIMARY KEY REFERENCES chats(id) ON DELETE CASCADE, payload TEXT NOT NULL)')
        row = c.execute('SELECT payload FROM chat_settings WHERE chat_id=?',(ident,)).fetchone()
        if row:
            return json.loads(row[0])
        row = c.execute('SELECT payload FROM turns WHERE chat_id=? ORDER BY id DESC LIMIT 1',(ident,)).fetchone()
        last = json.loads(row[0]) if row else {}
        return {'mode':last.get('_source_mode','auto'),'documents':last.get('_document_ids',[])}

def save_research_settings(ident, mode, documents):
    with connection() as c:
        c.execute('CREATE TABLE IF NOT EXISTS chat_settings(chat_id TEXT PRIMARY KEY REFERENCES chats(id) ON DELETE CASCADE, payload TEXT NOT NULL)')
        c.execute('INSERT OR REPLACE INTO chat_settings VALUES(?,?)',(ident,json.dumps({'mode':mode,'documents':documents})))
