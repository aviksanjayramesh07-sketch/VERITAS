from app.core import research_store as r
from app.core.evaluation import summarize
from app.ui.research_lab import graph_source
import pytest


def test_history(tmp_path, monkeypatch):
    monkeypatch.setattr(r,'DB',tmp_path/'research.db')
    i=r.record('question',{'answer':'test','decision':'answer'},r.revision())
    assert r.recent_answers()[0]['id']==i
    assert r.answer_detail(i)['answer']=='test'
    r.invalidate()
    assert r.answer_detail(i)['stale']
    assert r.answer_detail('missing') is None


def test_paired():
    header='question_id,system,correct,complete,unsupported,seconds,api_attempts\n'
    metrics, excluded=summarize(header+'1,LLM,0,0,1,1,1\n1,Basic RAG,1,0,0,2,1\n1,VERITAS,1,1,0,3,2\n2,LLM,1,1,0,1,1\n')
    assert excluded==1 and metrics[2]['accuracy']==100 and metrics[0]['unsupported_rate']==100
    with pytest.raises(ValueError): summarize(header+'1,LLM,1,1,0,1,1\n')


def test_graph():
    dot=graph_source({'stale':True,'dependencies':[{'claim':'a"b','url':'https://example.com'}]})
    assert 'a -> c0' in dot and 'c0 -> u0' in dot and 'stale' in dot and '\\"' in dot
