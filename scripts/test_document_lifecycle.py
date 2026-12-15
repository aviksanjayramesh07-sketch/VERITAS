from app.core import document_catalog as catalog

def test_retirement_and_replacement(tmp_path, monkeypatch):
    monkeypatch.setattr(catalog,'DB',tmp_path/'catalog.db')
    metadata = [{'document_id':'a','file_name':'old'},{'document_id':'b','file_name':'new'}]
    assert all(d['active'] for d in catalog.inventory(metadata))
    catalog.retire('a','b')
    rows = catalog.inventory(metadata)
    assert not rows[0]['active'] and rows[0]['replacement']=='b'
    assert rows[1]['active']
