"""Non-destructive document lifecycle; retired chunks remain for audit."""
import sqlite3
from pathlib import Path
from contextlib import closing
DB = Path(__file__).resolve().parents[2] / 'data' / 'document_lifecycle.db'

def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.execute('CREATE TABLE IF NOT EXISTS retired(id TEXT PRIMARY KEY, replacement TEXT)')
    c.execute("CREATE TABLE IF NOT EXISTS display_names(id TEXT PRIMARY KEY, name TEXT NOT NULL)")
    return c

def retired():
    with closing(connect()) as c:
        return dict(c.execute('SELECT id,replacement FROM retired'))

def retire(ident, replacement=None):
    if not ident or ident == replacement:
        raise ValueError('Invalid document replacement')
    with closing(connect()) as c, c:
        c.execute('INSERT INTO retired VALUES(?,?) ON CONFLICT(id) DO UPDATE SET replacement=excluded.replacement', (ident,replacement))

def inventory(metadata):
    inactive = retired()
    with closing(connect()) as c:
        aliases = dict(c.execute("SELECT id,name FROM display_names"))
    rows = {}
    for m in metadata:
        ident = m.get('document_id')
        if not ident: continue
        row = rows.setdefault(ident, {'id':ident,'name':aliases.get(ident,m.get('file_name',ident)),'chunks':0,'active':ident not in inactive,'replacement':inactive.get(ident)})
        row['chunks'] += 1
    return list(rows.values())


def rename(ident, name):
    name = name.strip()
    if not name or len(name)>250: raise ValueError('Invalid display name')
    with closing(connect()) as c, c:
        c.execute('INSERT OR REPLACE INTO display_names VALUES(?,?)',(ident,name))
