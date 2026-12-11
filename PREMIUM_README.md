# VERITAS Premium — first increment

Apply the supplied patch from the root of your existing `veritas-premium` branch. Do not replace the project folder, `.git`, `.env`, or `data`. The patch changes only the dashboard, requirements, theme and this guide. The existing requirements-lock.txt is a historical snapshot, not a regenerated lock for this increment.

## Run on Windows

In the existing activated virtual environment:

```powershell
python -m pip install -r requirements.txt
python -m pip check
python -m pytest scripts -q
python -m uvicorn app.api.server:app --host 127.0.0.1 --port 8000
```

In a second activated terminal from the project root:

```powershell
python -m streamlit run app/ui/dashboard.py
```

## Demonstration

1. Ask who founded Microsoft and in which year. Inspect answer, evidence and verification assessments. Exact scores vary.
2. Ask for an unavailable exact daily revenue. Expect abstention when evidence is insufficient.
3. Open Knowledge Base and upload demo_document.txt. Query a fact from it.
4. Open Memory Center, save a test memory, then query it. Open Proactive monitoring, register the demo site and verify a meaningful change using Check Now. Existing monitoring behavior is unchanged.
5. Return to Ask VERITAS: the latest result should remain visible. Export it as JSON. Try Activity and System Health.

## Implementation and limits

`app/ui/dashboard.py` selects one workspace per rerun. Session state retains up to ten results; questions remain independent, not contextual follow-ups. Health checks are cached for 30 seconds. Generated answers no longer use unsafe HTML. The minimum assessment score is displayed instead of the maximum; it is not a calibrated probability. The theme uses native Streamlit styling with a small CSS layer. No new frontend framework or local model is introduced. Default NumPy/SQLite installation is assumed; optional FAISS needs separate installation. No backend logic was changed. Automatic stale-answer invalidation, claim-level attribution and contextual follow-ups are not implemented in this increment.

## Validation

Python compilation passed. Full pytest collection was blocked by missing google-genai; dependency installation was blocked by network/DNS restrictions in the build environment. Browser rendering, live APIs, both laptop resource measurements and regression tests remain to be verified locally. Existing runtime data and API credentials are not included in the patch.
