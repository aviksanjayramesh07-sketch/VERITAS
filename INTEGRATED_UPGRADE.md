# VERITAS integrated upgrade

Stop both servers. Extract this ZIP into the existing project root, replacing matching files only. No data, .env, Git metadata or API keys are included. Run `python -m pytest scripts -q`, then restart FastAPI and Streamlit.

Changes: sidebar follow-up toggle, bounded recent question context, conservative current-role date handling, default one retrieval retry (existing MAX_RETRIES environment override still applies), no SDK automatic Groq retries and no immediate retry on 429, clearer quota errors, manual source-change warning for session answers, claim deduplication. Existing assessment-level source traceability remains.

Limitations: no persistent answer-fact DAG, automatic invalidation, claim-specific citations, API usage meter, or cross-query cache. Source-change warning checks only matching URLs in latest 200 notifications and can include changes predating the answer. Current-role classification is heuristic and still requires verifier sufficiency. Full suite requires project dependencies and local configuration; no live API calls were made during preparation.
