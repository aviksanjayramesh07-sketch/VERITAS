from app.core import conversations as c

def test_persistence_and_isolation(tmp_path,monkeypatch):
    monkeypatch.setattr(c,'DB',tmp_path/'chats.db')
    a,b=c.create(),c.create()
    c.append(a,'Question',{'result':{'answer':'Answer'}})
    assert c.history(b)==[]
    assert c.history(a)[0][1]=='Question'
    assert 'never as evidence' in c.contextual_query('Followup',c.history(a))
    c.rename(a,'Renamed')
    assert dict(c.list_chats())[a]=='Renamed'
    c.delete(a)
    assert c.history(a)==[] and b in dict(c.list_chats())
