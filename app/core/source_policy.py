from contextvars import ContextVar
from contextlib import contextmanager

policy = ContextVar("source_policy", default=("auto", ()))

@contextmanager
def restrict(mode="auto", document_ids=()):
    token = policy.set((mode, tuple(document_ids)))
    try:
        yield
    finally:
        policy.reset(token)

def sources(planned):
    mode, _ = policy.get()
    return list(planned) if mode == "auto" else [mode]

def eligible(metadata):
    mode, ids = policy.get()
    return mode != "documents" or not ids or metadata.get("document_id") in ids
