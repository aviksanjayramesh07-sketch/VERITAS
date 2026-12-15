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

def append(ident, question, payload):
    with connection() as c:
        c.execute('INSERT INTO turns(chat_id,question,payload) VALUES(?,?,?)',(ident,question,json.dumps(payload,ensure_ascii=False)))
        c.execute("UPDATE chats SET updated=?,title=CASE WHEN title='New chat' THEN ? ELSE title END WHERE id=?",(time.time(),question[:65],ident))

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
