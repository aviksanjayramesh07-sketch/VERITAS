from app.core import research_store as r


def test_dependency_and_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(r,'DB',tmp_path/'index.db')
    result={'decision':'answer','answer':'A','verification':{'assessments':[{'sufficient':True,'supported_claims':['A'],'supporting_evidence_ids':['E1'],'evidence':[{'evidence_id':'E1','url':'https://example.com/a'}]}]}}
    ident=r.record('q',result,r.revision())
    assert r.lookup('q')==(ident,result)
    assert r.stats()['dependencies']==1
    r.invalidate('https://example.com/a/')
    assert r.lookup('q') is None and r.status(ident)['stale']


def test_concurrent_invalidation(tmp_path, monkeypatch):
    monkeypatch.setattr(r,'DB',tmp_path/'index.db')
    rev=r.revision()
    r.invalidate()
    ident=r.record('q',{'decision':'answer'},rev)
    assert r.status(ident)['stale']
    assert r.lookup('q') is None


def test_usage(tmp_path, monkeypatch):
    monkeypatch.setattr(r,'DB',tmp_path/'index.db')
    from types import SimpleNamespace as NS
    client=NS(chat=NS(completions=NS(create=lambda **kw:'ok')))
    assert r.groq_call(client,model='test')=='ok'
    assert r.stats()['groq_attempts']==1
