from app.core.claim_links import validated_links
from app.core import research_store as r

def test_claim_links():
    assert validated_links(['A','B'], {'A':['E1','E1','fake'],'B':['E2']}, {'E1','E2'}) == {'A':['E1'],'B':['E2']}

def test_bad_url():
    assert r.url_key('http://[') == ''

def test_old_cache_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(r,'DB',tmp_path/'index.db')
    with r.connect() as c:
        c.execute('INSERT INTO answers VALUES(?,?,?,?,?,?)', ('id','q','{}',r.time.time(),0,1))
    assert r.lookup('q') is None
