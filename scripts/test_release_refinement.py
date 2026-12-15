from app.core import conversations
from app.monitoring import change_store
from concurrent.futures import ThreadPoolExecutor

def test_short_title():
    assert conversations.short_title('What are the fellowship amount application deadline available seats and minimum CGPA?').endswith('…')
    assert conversations.short_title('Short question') == 'Short question'

def test_atomic_monitoring_notification(tmp_path, monkeypatch):
    monkeypatch.setattr(change_store, 'DATA_DIR', tmp_path)
    monkeypatch.setattr(change_store, 'DB_PATH', tmp_path/'monitor.db')
    ident = change_store.create_source('Test', 'https://example.com', 'old', 5)
    def record(_):
        return change_store.record_notification(ident, 'old', 'new', 'changed', True, advance_snapshot=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(record, range(2)))
    assert sum(bool(x) for x in results) == 1
    assert len(change_store.list_notifications()) == 1
