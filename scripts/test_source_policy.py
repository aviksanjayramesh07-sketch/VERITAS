from app.core.source_policy import restrict, sources, eligible

def test_policy_isolation():
    assert sources(["web"]) == ["web"]
    with restrict("documents", ["a"]):
        assert sources(["web", "memory"]) == ["documents"]
        assert eligible({"document_id":"a"})
        assert not eligible({"document_id":"b"})
    assert sources(["web"]) == ["web"]
