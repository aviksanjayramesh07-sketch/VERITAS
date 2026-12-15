from app.core import document_catalog as d, research_store as r
from app.ui.release_helpers import outcome
from app.ui.research_lab import graph_source

def test_alias_preserves_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(d,'DB',tmp_path/'docs.db')
    d.rename('id','Readable.pdf')
    d.retire('id','new')
    row=d.inventory([{'document_id':'id','file_name':'old.pdf'}])[0]
    assert row['name']=='Readable.pdf' and row['id']=='id' and not row['active'] and row['replacement']=='new'

def test_document_graph(tmp_path, monkeypatch):
    monkeypatch.setattr(r,'DB',tmp_path/'research.db')
    result={'answer':'yes','decision':'answer','_source_mode':'documents','_document_ids':['doc'],'verification':{'assessments':[{'supporting_evidence_ids':['E1'],'evidence':[{'evidence_id':'E1','title':'file.pdf'},{'evidence_id':'E2','title':'unrelated.pdf'}]}]}}
    ident=r.record('q',result,r.revision())
    detail=r.answer_detail(ident)
    assert detail['source_mode']=='documents' and detail['document_ids']==['doc']
    dot=graph_source(detail)
    assert 'file.pdf' in dot and 'unrelated.pdf' not in dot

def test_outcomes():
    assert outcome({'status':'success','decision':'abstain'})=='Abstained'
    assert outcome({'status':'failure'})=='Error'
    assert outcome({'status':'success','details':{'answer_status':'verified'}})=='Verified'
    assert outcome({'status':'success','decision':'answer'})=='Completed (legacy)'
