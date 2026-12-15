"""Local evidence dependency index and opt-in, short-lived research cache."""
import json
import sqlite3
import time
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlsplit, urlunsplit
from contextlib import closing

DB = Path(__file__).resolve().parents[2] / 'data' / 'research_index.db'
TTL = 300
CACHE_VERSION = 3


def url_key(url):
    try:
        p = urlsplit(str(url or ''))
    except ValueError:
        return ''
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip('/'), p.query, '')) if p.scheme in ('http', 'https') and p.netloc else ''


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=5)
    c.executescript('''CREATE TABLE IF NOT EXISTS answers(id TEXT PRIMARY KEY, query TEXT, payload TEXT, created REAL, stale INTEGER DEFAULT 0, cacheable INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS dependencies(answer_id TEXT, claim TEXT, url TEXT, PRIMARY KEY(answer_id,claim,url));
    CREATE INDEX IF NOT EXISTS dep_url ON dependencies(url);
    CREATE TABLE IF NOT EXISTS events(kind TEXT PRIMARY KEY, count INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS revision(id INTEGER PRIMARY KEY CHECK(id=1), value INTEGER);
    INSERT OR IGNORE INTO revision VALUES(1,0);''')
    return c


def revision():
    with closing(connect()) as c:
        return c.execute('SELECT value FROM revision WHERE id=1').fetchone()[0]


def record(query, result, started_revision):
    edges = set()
    assessments = (result.get('verification') or {}).get('assessments', [])
    for a in assessments:
        if not a.get('sufficient'): continue
        ids = set(a.get('supporting_evidence_ids', []))
        for e in a.get('evidence', []):
            if e.get('evidence_id') in ids and url_key(e.get('url')):
                for claim in a.get('supported_claims', []):
                    linked = a.get("claim_evidence", {}).get(claim)
                    if not linked or e["evidence_id"] in linked:
                        edges.add((str(claim), url_key(e['url'])))
    ident = uuid4().hex
    with closing(connect()) as c, c:
        c.execute('BEGIN IMMEDIATE')
        changed = c.execute('SELECT value FROM revision WHERE id=1').fetchone()[0] != started_revision
        cacheable = bool(edges and result.get('decision') == 'answer' and not changed)
        c.execute('INSERT INTO answers VALUES(?,?,?,?,?,?)', (ident,query,json.dumps(dict(result, _cache_version=CACHE_VERSION)),time.time(),int(changed),int(cacheable)))
        c.executemany('INSERT INTO dependencies VALUES(?,?,?)', [(ident,claim,url) for claim,url in edges])
    return ident


def lookup(query):
    with closing(connect()) as c:
        row = c.execute('SELECT id,payload FROM answers WHERE query=? AND stale=0 AND cacheable=1 AND created>=? ORDER BY created DESC LIMIT 1',(query,time.time()-TTL)).fetchone()
    if not row:
        return None
    payload = json.loads(row[1])
    if payload.pop("_cache_version", None) != CACHE_VERSION:
        return None
    return row[0], payload


def invalidate(url=None):
    with closing(connect()) as c, c:
        c.execute('UPDATE revision SET value=value+1 WHERE id=1')
        c.execute('UPDATE answers SET cacheable=0')
        if url and url_key(url):
            c.execute('UPDATE answers SET stale=1 WHERE id IN (SELECT answer_id FROM dependencies WHERE url=?)',(url_key(url),))
        else:
            c.execute('UPDATE answers SET stale=1')


def status(ident):
    with closing(connect()) as c:
        row=c.execute('SELECT stale,created FROM answers WHERE id=?',(ident,)).fetchone()
    return {'known':bool(row),'stale':bool(row and row[0]),'age_seconds':int(time.time()-row[1]) if row else None}


def event(kind):
    try:
        with closing(connect()) as c,c:
            c.execute('INSERT INTO events VALUES(?,1) ON CONFLICT(kind) DO UPDATE SET count=count+1',(kind,))
    except (OSError,sqlite3.Error):
        pass


def groq_call(client, **kwargs):
    event('groq_attempts')
    try:
        return client.chat.completions.create(**kwargs)
    except Exception as exc:
        if getattr(exc,'status_code',None)==429: event('groq_429')
        raise


def stats():
    with closing(connect()) as c:
        return {'answers':c.execute('SELECT count(*) FROM answers').fetchone()[0], 'stale':c.execute('SELECT count(*) FROM answers WHERE stale=1').fetchone()[0], 'dependencies':c.execute('SELECT count(*) FROM dependencies').fetchone()[0], **dict(c.execute('SELECT kind,count FROM events'))}


def recent_answers(limit=50):
    with closing(connect()) as c:
        rows = c.execute('SELECT id,query,created,stale FROM answers ORDER BY created DESC LIMIT ?', (max(1,min(200,int(limit))),)).fetchall()
    return [dict(id=i,query=q,created=t,stale=bool(s)) for i,q,t,s in rows]


def answer_detail(ident):
    with closing(connect()) as c:
        row = c.execute('SELECT query,payload,created,stale FROM answers WHERE id=?',(ident,)).fetchone()
        if not row: return None
        edges = c.execute('SELECT claim,url FROM dependencies WHERE answer_id=? ORDER BY claim,url',(ident,)).fetchall()
    payload = json.loads(row[1])
    return dict(id=ident,query=row[0],answer=payload.get('answer'),created=row[2],stale=bool(row[3]),dependencies=[dict(claim=a,url=b) for a,b in edges], assessments=(payload.get('verification') or {}).get('assessments', []), source_mode=payload.get('_source_mode'), document_ids=payload.get('_document_ids', []), answer_status=payload.get('answer_status'))
