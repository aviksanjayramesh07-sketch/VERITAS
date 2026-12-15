
import streamlit as st
import requests
import os
import json
from html import escape
from datetime import datetime
from collections import defaultdict
from app.core import conversations as chats
from urllib.parse import urlsplit, urlunsplit

API_URL = os.getenv("VERITAS_API_URL", "http://127.0.0.1:8000").rstrip("/")

st.set_page_config(
    page_title="VERITAS",
    page_icon="V",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Lightweight, local styling: no external fonts or assets.
st.markdown("""
<style>
.stApp {background:#ffffff; color:#202936;}
.block-container {max-width: 1000px; padding-top: 2.5rem; padding-bottom: 5rem;}
section[data-testid="stSidebar"] {background:#F5F5F7; border-right:1px solid #E0E7F0;}
h1,h2,h3 {color:#242529 !important; letter-spacing:-0.025em;}
a {color:#41434A !important;}
div[data-testid="stMetric"] {border:1px solid #E0E7F0; border-radius:12px; padding:10px 14px; background:#F8FAFD;}
div[data-testid="stMetricValue"] {color:#242529; font-size:1.65rem;}
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {border-radius:9px; font-weight:600; border-color:#DCE5F0;}
button[kind="primary"] {background:#242529 !important; color:white !important; border-color:#242529 !important;}
button[kind="primary"] p {color:white !important;}
[data-testid="stChatInput"] button {color:#242529 !important;}
[data-testid="stChatMessage"] {padding:0.6rem 0.8rem; border-radius:12px;}
[data-testid="stChatMessage"] p {line-height:1.5;}
[data-testid="stChatMessage"] {margin:0; padding:.35rem .65rem;}
[data-testid="stVerticalBlock"] {gap:.65rem;}
.veritas-brand {display:flex;align-items:center;gap:12px;margin-bottom:8px;}
.veritas-brand strong {font-size:1.35rem;letter-spacing:.12em;color:#242529;}
.veritas-brand small {display:block;color:#64748B;font-size:.75rem;letter-spacing:0;}
.veritas-status {font-size:.82rem;margin:8px 0;color:#166534;}
.veritas-offline {color:#B45309;}
.veritas-welcome {text-align:center;padding:2rem 0 1rem;color:#242529;}
.veritas-welcome h1 {font-size:2rem;margin:0;}
.veritas-welcome p {color:#64748B;margin-top:.6rem;}

[data-testid="stToolbar"] {visibility:hidden;}
.block-container {max-width:1400px;padding-top:3.5rem;padding-bottom:2rem;}
section[data-testid="stSidebar"] {background:#242529;color:#E5E7EB;}
section[data-testid="stSidebar"] .veritas-brand strong, section[data-testid="stSidebar"] .veritas-brand small, section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#D5D8DF !important;}
section[data-testid="stSidebar"] button {background:#34363C;color:#F5F5F7;border-color:#50535B;}
section[data-testid="stSidebar"] button[kind="primary"] {background:#525762 !important;border-color:#9299A5 !important;}
section[data-testid="stSidebar"] button {min-height: 2rem; padding:.25rem .5rem;}
section[data-testid="stSidebar"] button p {color:#F5F5F7 !important;}
.veritas-welcome {text-align:left;padding:1rem 0 .5rem;}
[data-testid="stChatInput"] textarea {min-height:44px !important;max-height:120px !important;}
[data-testid="stChatInput"] {min-height:0 !important;}

/* Sidebar widgets: scoped to avoid changing the approved white workspace. */
section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] label p,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {color:#F5F5F7 !important;}
section[data-testid="stSidebar"] [data-testid="stExpander"] details,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary:focus {background:#34363C !important;color:#F5F5F7 !important;border-color:#50535B !important;}
section[data-testid="stSidebar"] summary svg {fill:#F5F5F7 !important;color:#F5F5F7 !important;}
section[data-testid="stSidebar"] [data-baseweb="select"] > div,
section[data-testid="stSidebar"] [data-baseweb="input"],
section[data-testid="stSidebar"] [data-baseweb="base-input"],
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {background:#41434A !important;color:#F5F5F7 !important;border-color:#9299A5 !important;}
section[data-testid="stSidebar"] [data-baseweb="select"] span,
section[data-testid="stSidebar"] [data-baseweb="select"] input,
section[data-testid="stSidebar"] input {color:#F5F5F7 !important;-webkit-text-fill-color:#F5F5F7;}
section[data-testid="stSidebar"] input::placeholder {color:#B8BEC8 !important;-webkit-text-fill-color:#B8BEC8;}
section[data-testid="stSidebar"] [data-baseweb="select"] svg {fill:#F5F5F7 !important;}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small {color:#D5D8DF !important;}
section[data-testid="stSidebar"] [data-baseweb="tag"] {background:#525762 !important;color:#FFFFFF !important;}
/* Chat identity and evidence state */
.veritas-turn-label {font-size:.78rem;font-weight:700;letter-spacing:.06em;color:#41434A;margin:.15rem 0 .35rem;}
.veritas-answer-heading {display:flex;align-items:center;gap:.65rem;flex-wrap:wrap;margin:.35rem 0 .5rem;}
.veritas-answer-heading strong {letter-spacing:.10em;color:#242529;font-size:.85rem;}
.veritas-evidence-state {font-size:.76rem;font-weight:600;border:1px solid #D5D8DF;border-radius:6px;padding:.2rem .5rem;color:#41434A;}
.veritas-evidence-state.verified {color:#166534;border-color:#A7C8B1;background:#F0F7F2;}
.veritas-evidence-state.partial {color:#854D0E;border-color:#D8C4A1;background:#FFFAF0;}
[data-testid="stChatMessage"] {background:transparent;}


/* Research response only: no global or sidebar overrides. */
.veritas-question {font-size:1.22rem;line-height:1.5;font-weight:600;color:#0F172A;margin:.25rem 0 .9rem;white-space:pre-wrap;overflow-wrap:anywhere;}
.veritas-turn-label {color:#475569;letter-spacing:.10em;}
.veritas-answer-heading {justify-content:space-between;border-top:1px solid #E2E8F0;padding-top:.8rem;margin-bottom:.65rem;}
.veritas-answer-heading strong {color:#0F172A;}
.veritas-evidence-state {border:0;background:transparent;color:#475569;}
.veritas-evidence-state.verified,.veritas-evidence-state.partial {background:transparent;}
.veritas-evidence-summary {font-size:.82rem;color:#475569;line-height:1.6;margin:.6rem 0;}


/* Sidebar contrast fix: BaseWeb nested controls and selected values. */
section[data-testid="stSidebar"] [data-baseweb="select"] div,
section[data-testid="stSidebar"] [data-baseweb="select"] input {
    background-color:#171E2B !important;
    color:#F8FAFC !important;
    -webkit-text-fill-color:#F8FAFC !important;
}
section[data-testid="stSidebar"] [data-baseweb="select"] input::placeholder {
    color:#94A3B8 !important;-webkit-text-fill-color:#94A3B8 !important;
}
section[data-testid="stSidebar"] [data-baseweb="select"] svg {color:#94A3B8 !important;fill:#94A3B8 !important;}
section[data-testid="stSidebar"] [data-baseweb="select"] [data-baseweb="tag"],
section[data-testid="stSidebar"] [data-baseweb="select"] [data-baseweb="tag"] span {background:#1E293B !important;color:#F8FAFC !important;}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {background:#171E2B !important;}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] span {color:#94A3B8 !important;}
/* Dropdown menus are rendered in a portal; keep their own text and background paired. */
[data-baseweb="popover"] [role="listbox"] {background:#171E2B !important;color:#F8FAFC !important;}
[data-baseweb="popover"] [role="option"],
[data-baseweb="popover"] [role="option"] * {background:#171E2B !important;color:#F8FAFC !important;}
[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] [role="option"]:hover * ,
[data-baseweb="popover"] [role="option"][aria-selected="true"],
[data-baseweb="popover"] [role="option"][aria-selected="true"] * {background:#1E293B !important;color:#F8FAFC !important;}

/* VERITAS MIDNIGHT SAPPHIRE PRO BEGIN */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {background-color:#EDF3FC !important;color:#10203B;}
[data-testid="stMain"] :is(h1,h2,h3,h4), .veritas-question, .veritas-answer-heading strong {color:#10203B !important;}
[data-testid="stMain"] [data-testid="stMarkdownContainer"] {color:#10203B;}
.veritas-answer-heading, [data-testid="stMain"] hr {border-color:#D0DDEF !important;}
[data-testid="stMain"] :is([data-testid="stButton"],[data-testid="stDownloadButton"],[data-testid="stFormSubmitButton"]) button {background:#FFFFFF;color:#10203B;border-color:#D0DDEF;}
[data-testid="stMain"] :is([data-testid="stButton"],[data-testid="stDownloadButton"]) button:hover {background:#E2EDFC;color:#10203B;border-color:#3975DF;}
[data-testid="stMain"] button[kind="primary"] {background:#3975DF !important;border-color:#3975DF !important;color:#FFFFFF !important;}
[data-testid="stMain"] [data-testid="stExpander"] details {background:#FFFFFF;border-color:#D0DDEF;}
[data-testid="stBottomBlockContainer"], [data-testid="stBottom"] {background-color:#EDF3FC !important;}
[data-testid="stChatInput"] {background:#FFFFFF !important;border-color:#D0DDEF !important;}
[data-testid="stChatInput"] textarea {background:#FFFFFF !important;color:#10203B !important;}
[data-testid="stChatInput"] button:not(:disabled) {background:#3975DF !important;color:#FFFFFF !important;}
[data-testid="stChatInput"] button:not(:disabled) svg {fill:currentColor;}
section[data-testid="stSidebar"] {background:#0B1426 !important;color:#F8FAFC !important;border-color:#172640 !important;}
section[data-testid="stSidebar"] button {background:#172640 !important;color:#F8FAFC !important;border-color:#344966 !important;}
section[data-testid="stSidebar"] button[kind="primary"] {background:#3975DF !important;border-color:#3975DF !important;}
section[data-testid="stSidebar"] button:hover:not(:disabled) {background:#263C60 !important;border-color:#3975DF !important;}
section[data-testid="stSidebar"] [data-testid="stExpander"] :is(details,summary) {background:#172640 !important;color:#F8FAFC !important;border-color:#344966 !important;}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#93A8C7 !important;}
/* Match both Streamlit widget wrappers and BaseWeb surfaces. Repeated scope raises specificity above earlier patches. */
section[data-testid="stSidebar"][data-testid="stSidebar"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"]) :is([data-baseweb="select"],[data-baseweb="select"] *,[role="combobox"]) {background-color:#0B1426 !important;color:#F8FAFC !important;-webkit-text-fill-color:#F8FAFC !important;}
section[data-testid="stSidebar"][data-testid="stSidebar"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"]) [data-baseweb="select"] > div {border-color:#526A8B !important;}
section[data-testid="stSidebar"][data-testid="stSidebar"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"]) [data-baseweb="tag"],
section[data-testid="stSidebar"][data-testid="stSidebar"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"]) [data-baseweb="tag"] * {background-color:#263C60 !important;color:#F8FAFC !important;-webkit-text-fill-color:#F8FAFC !important;}
section[data-testid="stSidebar"][data-testid="stSidebar"] [data-baseweb="select"] svg {color:#93A8C7 !important;fill:currentColor !important;}
section[data-testid="stSidebar"][data-testid="stSidebar"] :is([data-baseweb="input"],[data-baseweb="base-input"],[data-testid="stTextInput"] input) {background:#0B1426 !important;color:#F8FAFC !important;-webkit-text-fill-color:#F8FAFC !important;border-color:#526A8B !important;}
section[data-testid="stSidebar"][data-testid="stSidebar"] input::placeholder {color:#93A8C7 !important;-webkit-text-fill-color:#93A8C7 !important;opacity:1 !important;}
section[data-testid="stSidebar"][data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {background:#0B1426 !important;border-color:#526A8B !important;color:#F8FAFC !important;}
section[data-testid="stSidebar"][data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] :is(small,span) {color:#93A8C7 !important;}
/* BaseWeb portals are outside sidebar; keep all menu foreground/background pairs readable. */
[data-baseweb="popover"] [role="listbox"], [data-baseweb="popover"] [role="option"], [data-baseweb="popover"] [role="option"] * {background:#0B1426 !important;color:#F8FAFC !important;-webkit-text-fill-color:#F8FAFC !important;}
[data-baseweb="popover"] [role="option"]:hover, [data-baseweb="popover"] [role="option"]:hover *, [data-baseweb="popover"] [role="option"][aria-selected="true"], [data-baseweb="popover"] [role="option"][aria-selected="true"] * {background:#263C60 !important;color:#F8FAFC !important;}
/* VERITAS MIDNIGHT SAPPHIRE PRO END */

/* VERITAS_PROMPT_FINAL — nested Streamlit chat surfaces */
[data-testid="stChatInput"][data-testid="stChatInput"],
[data-testid="stChatInput"][data-testid="stChatInput"] div,
[data-testid="stChatInput"][data-testid="stChatInput"] textarea {
    background: #FFFFFF !important;
    border-color: #D0DDEF !important;
    color: #10203B !important;
    -webkit-text-fill-color: #10203B !important;
}
[data-testid="stChatInput"] textarea::placeholder {
    color: #64748B !important;
    -webkit-text-fill-color: #64748B !important;
    opacity: 1 !important;
}
[data-testid="stChatInput"][data-testid="stChatInput"] button:not(:disabled) {
    background: #3975DF !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
[data-testid="stChatInput"][data-testid="stChatInput"] button:not(:disabled) * {
    background: transparent !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
[data-testid="stChatInput"] button:not(:disabled) svg {fill: currentColor !important;}
[data-testid="stChatInput"][data-testid="stChatInput"] button:disabled {
    background: #EDF3FC !important;
    color: #93A8C7 !important;
}
[data-testid="stChatInput"][data-testid="stChatInput"] button:disabled * {
    background: transparent !important;
    color: #93A8C7 !important;
    -webkit-text-fill-color: #93A8C7 !important;
}
</style>
""", unsafe_allow_html=True)

# --------------------------------------------------
# API HELPERS
# --------------------------------------------------

def format_timestamp(value):
    try:
        return datetime.fromisoformat(value).astimezone().strftime("%d %b %Y, %I:%M %p %Z")
    except (ValueError, TypeError):
        return str(value or "Unavailable")

def api_get(endpoint, timeout=15):
    return requests.get(f"{API_URL}{endpoint}", timeout=timeout)


def api_post(endpoint, timeout=180, **kwargs):
    return requests.post(
        f"{API_URL}{endpoint}",
        timeout=timeout,
        **kwargs,
    )


def api_delete(endpoint, timeout=15):
    return requests.delete(
        f"{API_URL}{endpoint}",
        timeout=timeout,
    )


def api_patch(endpoint, timeout=15, **kwargs):
    return requests.patch(
        f"{API_URL}{endpoint}",
        timeout=timeout,
        **kwargs,
    )


# --------------------------------------------------
# EVIDENCE HELPERS
# --------------------------------------------------

def evidence_key(item):
    """Create a stable key for identifying duplicate evidence."""

    url = item.get("url")

    if url:
        try:
            parsed = urlsplit(url.strip())
            normalized_url = urlunsplit((
                parsed.scheme.casefold(),
                parsed.netloc.casefold(),
                parsed.path.rstrip("/"),
                parsed.query,
                "",
            ))

            if normalized_url:
                return ("url", normalized_url)
        except Exception:
            pass

    content = " ".join(
        str(item.get("content") or "").casefold().split()
    )

    if content:
        return ("content", content)

    title = " ".join(
        str(item.get("title") or "").casefold().split()
    )

    if title:
        return ("title", title)

    return None


def collect_unique_evidence(assessments, subqueries):
    """Collect evidence from all result sections without duplicates."""

    unique = []
    seen = set()

    def add(items):
        for item in items or []:
            if not isinstance(item, dict):
                continue

            key = evidence_key(item)

            if key is None or key in seen:
                continue

            seen.add(key)
            unique.append(item)

    for assessment in assessments:
        add(assessment.get("evidence", []))

    for subquery in subqueries:
        add(subquery.get("evidence", []))

    return unique


def show_evidence(evidence, index, flat=False):
    title = evidence.get("title") or "Untitled source"
    source = evidence.get("source") or "Unknown"
    content = evidence.get("content") or "No content available."
    url = evidence.get("url")

    metadata = evidence.get("metadata") or {}
    title = metadata.get("file_name") or title
    page_number = metadata.get("page")
    location = f" · Page {page_number}" if page_number is not None else ""
    with (st.container() if flat else st.expander(f"E{index} | {title}{location}")):
        if flat:
            st.markdown(f"**E{index} | {title}{location}**")
        st.caption(f"Source type: {source.upper()}")

        if url:
            st.markdown(f"[Open original source]({url})")

        st.write(content)

        score = evidence.get("score")
        if isinstance(score, (int, float)):
            st.caption(f"Retrieval score: {score:.3f}")

        if source.lower() == "documents" and page_number is None:
            st.caption("Page number unavailable in stored evidence.")
        if metadata and not flat:
            with st.expander("Source metadata"):
                st.json(metadata)


# --------------------------------------------------
# QUERY RESULT DISPLAY
# --------------------------------------------------

def show_query_result(data):
    result = data.get("result", data)

    if not isinstance(result, dict):
        st.write(result)
        return

    decision = result.get("decision", "unknown")
    verification = result.get("verification") or {}
    assessments = verification.get("assessments") or []
    subqueries = result.get("subqueries") or []

    all_evidence = collect_unique_evidence(
        assessments,
        subqueries,
    )

    if decision == "answer":
        st.success("Evidence verification passed")
    elif decision == "answer_with_gaps":
        st.warning(
            "Partial answer: some aspects remain unverified."
        )
    elif decision == "abstain":
        st.error(
            "VERITAS could not verify a sufficiently supported answer."
        )
    else:
        st.info(f"Decision: {decision}")

    answer = result.get("answer")
    answer_status = result.get("answer_status")

    if answer and answer_status == "verified":
        st.write(answer)

    elif answer and answer_status == "partially_verified":
        st.write(answer)

    else:
        st.error(
            answer
            or "No sufficiently supported answer could be generated."
        )

    verified_claims = result.get("verified_claims") or []

    if verified_claims:
        st.caption(
            f"{len(verified_claims)} verified claim(s) included."
        )

    if verified_claims and answer_status in ("verified", "partially_verified"):
        with st.expander("Claim evidence — source traceability"):
            st.caption("Claim-specific links are model-assessed; older results may use assessment-level links.")
            for claim in verified_claims:
                st.write(claim)
                seen = set()
                for assessment in assessments:
                    if not assessment.get("sufficient") or claim not in assessment.get("supported_claims", []):
                        continue
                    specific = (assessment.get("claim_evidence") or {}).get(claim)
                    ids = set(specific or assessment.get("supporting_evidence_ids") or [])
                    st.caption("Claim-specific mapping" if specific else "Assessment-level fallback")
                    for source in assessment.get("evidence") or []:
                        if source.get("evidence_id") not in ids:
                            continue
                        key = evidence_key(source)
                        if key is None or key in seen:
                            continue
                        seen.add(key)
                        title = source.get("title") or "Untitled source"
                        st.caption(title)
                        url = source.get("url")
                        if isinstance(url, str) and urlsplit(url).scheme in ("http", "https"):
                            st.link_button("Open source", url)
                        else:
                            st.caption(str(source.get("content") or "")[:400])
                if not seen:
                    st.caption("No linked supporting source returned.")

    unresolved = result.get("unresolved_aspects") or []

    if unresolved:
        st.subheader("Unresolved Aspects")

        for item in unresolved:
            if isinstance(item, dict):
                st.markdown(
                    f"**Query:** {item.get('query', 'Unspecified query')}"
                )
                st.markdown(
                    f"- {item.get('aspect', 'Unspecified aspect')}"
                )
            else:
                st.markdown(f"- {item}")

    confidence_values = [
        item.get("confidence")
        for item in assessments
        if isinstance(item.get("confidence"), (int, float))
    ]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Minimum verification confidence",
        f"{min(confidence_values):.0%}"
        if confidence_values else "N/A",
    )

    col2.metric(
        "Unique Evidence Retrieved",
        len(all_evidence),
    )

    col3.metric(
        "Retries used",
        result.get("retries_used", 0),
    )

    st.caption("Model-assessed evidence score; not a calibrated probability of correctness.")
    message = verification.get("message")
    if message:
        st.caption(message)

    if not st.checkbox("Show supporting evidence and technical details", key="veritas_show_details"):
        return

    # VERIFICATION DETAILS

    st.divider()
    st.subheader("Verification Details")

    if assessments:
        for number, assessment in enumerate(assessments, start=1):
            with st.expander(f"Assessment {number}"):

                st.write(
                    "Subquery:",
                    assessment.get("query", "N/A"),
                )

                st.write(
                    "Status:",
                    "Sufficient"
                    if assessment.get("sufficient")
                    else "Insufficient",
                )

                confidence = assessment.get("confidence")
                if confidence is not None:
                    st.write(f"Confidence: {confidence:.0%}")

                if assessment.get("reasoning"):
                    st.write(assessment["reasoning"])

                claims = assessment.get("supported_claims") or []

                if claims:
                    st.markdown("**Supported claims**")
                    for claim in claims:
                        st.markdown(f"- {claim}")

                unsupported = (
                    assessment.get("unsupported_aspects") or []
                )

                if unsupported:
                    st.markdown("**Unresolved aspects**")
                    for aspect in unsupported:
                        st.markdown(f"- {aspect}")

                evidence_ids = assessment.get(
                    "supporting_evidence_ids",
                    [],
                )

                if evidence_ids:
                    st.caption(
                        "Supporting evidence IDs: "
                        + ", ".join(map(str, evidence_ids))
                    )

    else:
        st.info(
            "No detailed verification assessments were returned."
        )

    # RETRIEVAL PLAN

    st.divider()
    st.subheader("Retrieval Plan")

    for subquery in subqueries:
        with st.expander(
            f"Retrieval plan: {subquery.get('query', 'Unknown query')}"
        ):
            st.write(
                "Freshness sensitive:",
                subquery.get("freshness_sensitive", False),
            )

            st.write(
                "Sources requested:",
                ", ".join(subquery.get("sources_requested", [])),
            )

            st.write(
                "Source status:",
                subquery.get("source_status", {}),
            )

            st.write(
                "Evidence for this subquery:",
                subquery.get("evidence_count", 0),
            )

    # UNIQUE EVIDENCE

    st.divider()
    st.subheader("Evidence")

    st.caption(
        f"Showing {len(all_evidence)} unique evidence source(s). "
        "Duplicate URLs and content are displayed only once."
    )

    if all_evidence:
        for index, evidence in enumerate(all_evidence, start=1):
            show_evidence(evidence, index)
    else:
        st.info("No evidence details were returned.")

    with st.expander("Technical details — raw response"):
        st.json(result)


# --------------------------------------------------
# HEADER AND SIDEBAR
# --------------------------------------------------

@st.cache_data(ttl=30, show_spinner=False)
def backend_online():
    try:
        return api_get("/health", timeout=3).status_code == 200
    except requests.RequestException:
        return False


def render_turn_evidence(result, notifications):
    verification = result.get("verification") or {}
    assessments = verification.get("assessments", [])
    evidence = collect_unique_evidence(assessments, result.get("subqueries", []))
    scores = [a["confidence"] for a in assessments if isinstance(a.get("confidence"), (int, float))]
    confidence = f"{min(scores):.0%}" if scores else "Unavailable"
    st.markdown(f'<div class="veritas-evidence-summary">Minimum confidence: <strong>{confidence}</strong> · Distinct evidence items: <strong>{len(evidence)}</strong></div>', unsafe_allow_html=True)
    st.caption("AI-assessed evidence confidence, not a guarantee of accuracy.")
    assessment_tab, source_tab = st.tabs(["Verification details", f"Evidence ({len(evidence)})"])
    with assessment_tab:
        for gap in result.get("unresolved_aspects") or []:
            st.warning(gap.get("aspect", str(gap)) if isinstance(gap, dict) else str(gap))
        for number, assessment in enumerate(assessments, 1):
            with st.container():
                st.markdown(f"**Verification assessment {number}**")
                st.write(assessment.get("query", ""))
                st.write("Sufficient" if assessment.get("sufficient") else "Insufficient")
                st.write(assessment.get("reasoning") or "No reasoning stored.")
                for claim in assessment.get("supported_claims") or []:
                    st.write("Supported: " + str(claim))
                for gap in assessment.get("unsupported_aspects") or []:
                    st.warning(str(gap))
        if not assessments:
            st.caption("No detailed assessments stored for this answer.")
    with source_tab:
        groups = defaultdict(list)
        for i, item in enumerate(evidence, 1):
            meta = item.get("metadata") or {}
            groups[(item.get("source"), meta.get("document_id") or item.get("url") or item.get("title") or str(i))].append((i,item))
        st.caption(f"{len(groups)} unique sources")
        for entries in groups.values():
            first = entries[0][1]
            st.text(str((first.get("metadata") or {}).get("file_name") or first.get("title") or "Source"))
            st.caption(f"{len(entries)} retrieved excerpt(s)")
            for i,item in entries:
                show_evidence(item,i,flat=True)
    urls = {evidence_key(e) for e in evidence if e.get("url")}
    for n in notifications:
        if evidence_key({"url":n.get("source_url")}) in urls and n.get("source_url"):
            st.warning(n.get("summary", "Source changed"))

if "veritas_page" not in st.session_state:
    st.session_state.veritas_page = "Ask VERITAS"
if "chat_id" not in st.session_state:
    st.session_state.chat_id = chats.create()

with st.sidebar:
    st.markdown("""<div class="veritas-brand">
    <svg width="42" height="42" viewBox="0 0 48 48" aria-hidden="true">
    <rect width="48" height="48" rx="11" fill="#242529"/>
    <path d="M10 12 L24 37 L38 12 H30 L24 25 L18 12Z" fill="white"/>
    <path d="M30 12 H38 L24 37 L24 25Z" fill="#9299A5"/>
    </svg><div><strong>VERITAS</strong><small>Intelligence grounded in evidence.</small></div></div>""", unsafe_allow_html=True)
    if st.button("＋ New chat", type="primary", use_container_width=True):
        st.session_state.chat_id = chats.create()
        st.session_state.veritas_page = "Ask VERITAS"
        st.rerun()
    if st.button("Research workspace", key="sidebar_workspace", use_container_width=True):
        st.session_state.veritas_page = "Ask VERITAS"
        st.rerun()
    for name in ["Knowledge Base", "Memory Center", "Research Lab", "Monitoring", "Updates", "Activity", "System Health"]:
        if st.button("Evidence Lab" if name == "Research Lab" else name, key="nav_"+name, type="primary" if st.session_state.veritas_page == name else "secondary", use_container_width=True):
            st.session_state.veritas_page = name
            st.rerun()
    if st.session_state.veritas_page == "Ask VERITAS":
        ident = st.session_state.chat_id
        saved = chats.research_settings(ident)
        mode_key = "mode_" + ident
        docs_key = "docs_" + ident
        shortcut_mode = st.session_state.pop("shortcut_" + ident, None)
        if shortcut_mode in ("auto", "documents", "web", "memory"):
            chats.save_research_settings(ident, shortcut_mode, saved.get("documents", []))
            saved = chats.research_settings(ident)
            st.session_state[mode_key] = shortcut_mode
        with st.expander("Research settings", expanded=False):
            modes = ["auto", "documents", "web", "memory"]
            mode = st.selectbox("Research sources", modes, index=modes.index(saved["mode"]) if saved["mode"] in modes else 0, format_func=lambda x: {"auto":"Automatic research","documents":"Documents only","web":"Live web only","memory":"Memory only"}[x], key=mode_key)
            document_ids = saved.get("documents", [])
            inventory_ok = True
            if mode == "documents":
                try:
                    response = api_get("/documents", timeout=5)
                    response.raise_for_status()
                    available = {d['id']:d['name'] for d in response.json()['documents'] if d['active']}
                    missing = set(document_ids) - set(available)
                    document_ids = st.multiselect("Restrict to documents (empty = all active)", list(available), default=[x for x in document_ids if x in available], format_func=lambda x: available[x], key=docs_key)
                    if missing and not document_ids:
                        inventory_ok = False
                        st.warning("Previously selected documents are retired. Choose active documents or confirm all active.")
                        if st.button("Use all active documents"):
                            chats.save_research_settings(ident, mode, [])
                            st.rerun()
                except (requests.RequestException, KeyError, ValueError):
                    inventory_ok = False
                    st.warning("Document inventory unavailable. Research paused.")
            if inventory_ok and (mode != saved['mode'] or document_ids != saved.get('documents', [])):
                chats.save_research_settings(ident, mode, document_ids)
            attachment = st.file_uploader("Attach document", type=["pdf", "docx", "txt"], key="attach_"+ident)
            if st.button("Index attachment", disabled=attachment is None):
                try:
                    r = api_post("/documents/upload", timeout=300, files={"file": (attachment.name, attachment.getvalue(), attachment.type or "application/octet-stream")})
                    if r.ok: st.success("Document indexed. It is available in the knowledge base.")
                    else: st.error("Indexing failed.")
                except requests.RequestException: st.error("Backend unavailable.")
        st.caption({"auto":"Automatic research","documents":"Documents only","web":"Live web only","memory":"Memory only"}[mode])
    st.divider()
    st.caption("RECENT CONVERSATIONS")
    search = st.text_input("Find a chat", placeholder="Search titles", label_visibility="collapsed")
    for ident, title in chats.list_chats():
        if title == "New chat" and ident != st.session_state.chat_id and not chats.history(ident, 1): continue
        if search.casefold() not in title.casefold(): continue
        if st.button(title, key="chat_"+ident, use_container_width=True):
            st.session_state.chat_id = ident
            st.session_state.veritas_page = "Ask VERITAS"
            st.rerun()
    st.divider()
    st.caption("VERITAS 4.0")
    if backend_online():
        st.markdown('<div class="veritas-status">● Backend online</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="veritas-status veritas-offline">● Backend unavailable</div>', unsafe_allow_html=True)
    if st.button("Refresh connection", use_container_width=True):
        backend_online.clear()
        st.rerun()

page = st.session_state.veritas_page
if page != "Ask VERITAS":
    if st.button("← Back to workspace", key="workspace_back"):
        st.session_state.veritas_page = "Ask VERITAS"
        st.rerun()
    st.title("Evidence Lab" if page == "Research Lab" else page)

if page == "Ask VERITAS":
    ident = st.session_state.chat_id
    titles = dict(chats.list_chats())
    notifications = []
    try:
        r = api_get("/monitoring/notifications", timeout=3)
        if r.ok: notifications = r.json().get("notifications", [])
    except requests.RequestException:
        pass
    with st.sidebar.expander("Conversation settings"):
        title = st.text_input("Chat title", value=titles.get(ident,"New chat"), key="title_"+ident)
        if st.button("Rename chat"):
            chats.rename(ident,title)
            st.rerun()
        confirm = st.checkbox("Confirm deletion of this chat history", key="delete_"+ident)
        if st.button("Delete chat", disabled=not confirm):
            chats.delete(ident)
            remaining=chats.list_chats()
            st.session_state.chat_id=remaining[0][0] if remaining else chats.create()
            st.rerun()
        st.caption("Deleting a chat does not delete its separately stored research index or documents.")
        limit = st.slider("Recent turns", 10, 100, 30, step=10, key="limit_"+ident)
    history = chats.history(ident,limit)
    if not history:
        st.markdown('<div class="veritas-welcome"><h1>Knowledge, verified.</h1><p>Investigate. Understand. Stay informed.</p></div>', unsafe_allow_html=True)
    mode_key = "mode_"+ident
    if not history:
        shortcuts = st.columns(4)
        for col, label, value in zip(shortcuts, ["Explore documents", "Investigate live data", "Verify a claim", "Recall knowledge"], ["documents", "web", "auto", "memory"]):
            col.button(label, use_container_width=True, on_click=lambda v=value, chat=ident: st.session_state.update({"shortcut_"+chat:v}))
    with st.container():
        show_history = st.checkbox("Show earlier turns", key="earlier_"+ident) if len(history)>1 else False
        for turn, question, payload in (history if show_history else history[-1:]):
            result = payload.get("result", {})
            with st.container():
                st.markdown('<div class="veritas-turn-label">YOUR QUESTION</div>'
                            f'<div class="veritas-question">{escape(str(question))}</div>', unsafe_allow_html=True)
                state = result.get("answer_status")
                label, tone = {
                    "verified": ("Verified evidence", "verified"),
                    "partially_verified": ("Partially verified", "partial"),
                    "insufficient_evidence": ("Insufficient evidence", "neutral"),
                }.get(state, ("Insufficient evidence", "neutral") if result.get("decision") == "abstain" else ("Assessment unavailable", "neutral"))
                st.markdown(f'<div class="veritas-answer-heading"><strong>VERITAS</strong><span class="veritas-evidence-state {tone}">{label}</span></div>', unsafe_allow_html=True)
                st.write(result.get("answer", "No answer returned."))
                if result.get("research_id"):
                    try:
                        response = api_get("/research/status/"+result["research_id"], timeout=3)
                        if response.ok and response.json().get("stale"):
                            st.warning("Supporting evidence may have changed. Reverify before relying on this answer.")
                    except requests.RequestException:
                        st.caption("Freshness status unavailable.")
                evidence = collect_unique_evidence((result.get("verification") or {}).get("assessments", []), result.get("subqueries", []))
                urls = {evidence_key(e) for e in evidence if e.get("url")}
                for notice in notifications:
                    if notice.get("source_url") and evidence_key({"url":notice["source_url"]}) in urls:
                        st.warning("Knowledge update: " + notice.get("summary", "Source changed"))
                if payload.get("_revision_of"):
                    st.caption(f"Reverification of research #{payload['_revision_of']}")
                with st.expander("Evidence Lens", expanded=False):
                    render_turn_evidence(result, notifications)
                actions = st.columns([1, 1, 1, 4])
                if actions[0].button("Reverify", key=f"reverify_{turn}", help="Run a fresh evidence verification using the original research settings."):
                    try:
                        r = api_post("/query", json={"query":payload.get("_veritas_context_query",question),"reuse_recent":False,"source_mode":payload.get("_source_mode","auto"),"document_ids":payload.get("_document_ids",[])})
                        if r.ok:
                            revised = r.json()
                            revised.update({k:v for k,v in payload.items() if k in ("_veritas_context_query","_source_mode","_document_ids")})
                            revised["_revision_of"] = turn
                            chats.append(ident, question, revised)
                            st.rerun()
                        else: st.error("Reverification failed; original retained.")
                    except requests.RequestException: st.error("Backend unavailable; original retained.")
                if actions[1].checkbox("Copy text", key=f"copy_{turn}", help="Show answer in a copyable text block."):
                    st.code(str(result.get("answer", "")), language=None)
                actions[2].download_button("Save text", str(result.get("answer", "")), file_name=f"answer-{turn}.txt", key=f"answer_{turn}")
                actions[3].download_button("Export", json.dumps(payload, ensure_ascii=False, indent=2), file_name=f"research-{turn}.json", key=f"export_{turn}")
                st.divider()
    query = st.chat_input("What would you like to investigate?", max_chars=10000, key="research_input_"+ident, disabled=not inventory_ok)
    if query and query.strip() and inventory_ok:
        if st.session_state.get("research_busy"):
            st.warning("A research request is already running.")
            st.stop()
        st.session_state.research_busy = True
        st.markdown('<div class="veritas-turn-label">YOUR QUESTION</div>'
                    f'<div class="veritas-question">{escape(str(query))}</div>', unsafe_allow_html=True)
        with st.spinner("Research in progress · planning, retrieval and verification…"):
            try:
                effective=chats.contextual_query(query.strip(),history)
                response=api_post("/query",json={"query":effective,"reuse_recent":False,"source_mode":mode,"document_ids":document_ids if mode == "documents" else []})
                if response.ok:
                    payload=response.json()
                    payload["_veritas_context_query"]=effective
                    payload["_source_mode"]=mode
                    payload["_document_ids"]=document_ids if mode == "documents" else []
                    chats.append(ident,query.strip(),payload)
                    st.rerun()
                else:
                    st.error("API quota reached. Try again later." if response.status_code==429 else "Research failed. Check backend logs.")
            except requests.RequestException:
                st.error("Backend unavailable. Your existing chat history is preserved.")
            finally:
                st.session_state.research_busy = False


elif page == "Knowledge Base":


    st.write(
        "Upload documents to make them available for retrieval."
    )

    try:
        r = api_get("/documents")
        r.raise_for_status()
        docs = r.json()["documents"]
        active = {d["id"]:d["name"] for d in docs if d["active"]}
        names = {d["id"]: d["name"] for d in docs}
        st.caption(f"{len(active)} active · {len(docs)-len(active)} retired")
        search_doc = st.text_input("Search documents")
        filter_doc = st.radio("Document status", ["All", "Active", "Retired"], horizontal=True)
        for d in sorted(docs, key=lambda d: not d["active"]):
            if search_doc.casefold() not in d["name"].casefold() or (filter_doc != "All" and d["active"] != (filter_doc == "Active")): continue
            with st.container(border=True):
                st.write(d["name"])
                st.markdown((":green[● Active]" if d["active"] else ":gray[● Retired]") + f" · {d['chunks']} indexed chunks")
                if d.get("replacement"):
                    st.caption("Replaced by: " + names.get(d["replacement"], "Unavailable"))
                with st.expander("Document details"):
                    st.code(d["id"])
                    display = st.text_input("Display name", value=d["name"], key="display_"+d["id"])
                    if st.button("Rename", key="rename_doc_"+d["id"]):
                        r = api_patch("/documents/"+d["id"], json={"name":display})
                        if r.ok: st.rerun()
                        else: st.error(r.text)
        if active:
            old = st.selectbox("Manage document", list(active), format_func=lambda x:active[x])
            new = st.selectbox("Replacement (upload first)", [None]+[x for x in active if x != old], format_func=lambda x:active[x] if x else "None — retire only")
            confirm = st.checkbox("Confirm retirement; old evidence remains in history", key="retire_confirm_" + old + "_" + str(new))
            if st.button("Retire / replace", disabled=not confirm):
                response = api_post(f"/documents/{old}/retire", json={"replacement":new})
                if response.ok: st.rerun()
                else: st.error(response.text)
    except requests.RequestException:
        st.warning("Document inventory unavailable.")
    uploaded_file = st.file_uploader(
        "Choose a document",
        type=["pdf", "docx", "txt"],
    )

    if st.button(
        "Upload and Index Document",
        use_container_width=True,
    ):

        if uploaded_file is None:
            st.warning("Select a document first.")

        else:
            with st.spinner(
                "Extracting, embedding and indexing..."
            ):
                try:
                    response = requests.post(
                        f"{API_URL}/documents/upload",
                        files={
                            "file": (
                                uploaded_file.name,
                                uploaded_file.getvalue(),
                                uploaded_file.type
                                or "application/octet-stream",
                            )
                        },
                        timeout=300,
                    )

                    if response.status_code == 200:
                        data = response.json()

                        st.success("Document indexed successfully!")
                        st.write("Filename:", data.get("file_name"))
                        st.write(
                            "Chunks created:",
                            data.get("chunks_created"),
                        )
                    else:
                        st.error(response.text)

                except requests.RequestException as error:
                    st.error(str(error))


    st.divider()


    # --------------------------------------------------
    # MEMORY CENTER
    # --------------------------------------------------


elif page in ("Memory Center", "Monitoring", "Updates"):
    section = "Saved knowledge" if page == "Memory Center" else "Proactive monitoring"
    if section == "Saved knowledge":


        st.caption(
            "Persistent Episodic Memory — Information stored by VERITAS "
            "and retained across sessions."
        )

        try:
            response = api_get("/memories")

            if response.status_code == 200:
                memory_data = response.json()
                memories = memory_data.get("memories", [])

                col1, col2 = st.columns(2)

                col1.metric(
                    "Total Memories",
                    memory_data.get("total_count", 0),
                )

                col2.metric(
                    "Active Memories",
                    memory_data.get("active_count", 0),
                )

                search_memory = st.text_input("Search saved memories")
                for memory in memories:
                    if search_memory.casefold() not in memory["content"].casefold(): continue
                    with st.expander(memory["content"][:100] + " · " + memory["status"].title()):
                        st.write(memory["content"])
                        st.caption(format_timestamp(memory.get("created_at")))
                        if memory["status"] == "active":
                            edited = st.text_area("Edit memory", memory["content"], key="edit_"+memory["id"])
                            if st.button("Save revision", key="rev_"+memory["id"], disabled=not edited.strip() or edited.strip()==memory["content"]):
                                r = api_post("/memories", json={"content":edited,"supersedes_id":memory["id"],"metadata":memory.get("metadata",{})})
                                if r.ok: st.rerun()
                                else: st.error(r.text)
                            confirm = st.checkbox("Confirm deletion", key="confirm_mem_"+memory["id"])
                            if st.button("Delete memory", key="delete_mem_"+memory["id"], disabled=not confirm):
                                r = api_delete("/memories/"+memory["id"])
                                if r.ok: st.rerun()
                                else: st.error(r.text)
                with st.expander("Add memory"):
                    with st.form("add_memory", clear_on_submit=True):
                        content = st.text_area("Memory content")
                        if st.form_submit_button("Save memory"):
                            if not content.strip(): st.warning("Enter memory content.")
                            elif any(m["status"]=="active" and m["content"].strip()==content.strip() for m in memories): st.info("Memory already exists.")
                            else:
                                r = api_post("/memories", json={"content":content})
                                if r.ok: st.rerun()
                                else: st.error(r.text)
                st.caption("Saved memory is user-provided context, not independently verified external evidence.")

            else:
                st.error(response.text)

        except requests.RequestException as error:
            st.error(f"Memory API unavailable: {error}")


        st.divider()


        # --------------------------------------------------
        # ACTIVITY MONITORING
        # --------------------------------------------------


    else:


        if page == "Monitoring":
            st.write(
                "Monitor web pages for meaningful information changes. "
                "VERITAS detects changes, verifies them, "
                "and stores verified notifications."
            )


            # --------------------------------------------------
            # MANUAL CHECK NOW
            # --------------------------------------------------

            st.subheader("Run Monitoring")
            try:
                status = api_get("/monitoring/status", timeout=3)
                status.raise_for_status()
                st.markdown(":green[● Scheduler running]" if status.json().get("running") else ":orange[● Scheduler stopped]")
            except requests.RequestException:
                st.caption("Scheduler status unavailable.")

            if st.button("Check Now"):

                with st.spinner(
                    "Checking monitored sources and verifying changes..."
                ):
                    try:
                        result = api_post(
                            "/monitoring/check-now",
                            timeout=300,
                        )

                        if result.status_code == 200:
                            data = result.json()

                            st.success("Monitoring check completed.")

                            col1, col2 = st.columns(2)

                            col1.metric(
                                "Sources Checked",
                                data.get("sources_checked", 0),
                            )

                            col2.metric(
                                "Verified Changes",
                                data.get("verified_changes", 0),
                            )

                            st.subheader("Check Results")

                            for item in data.get("results", []):
                                status = item.get("status", "unknown")
                                source_id = item.get("source_id", "N/A")

                                with st.expander(
                                    f"Source {source_id} — {status.upper()}"
                                ):
                                    st.write("Status:", status)

                                    if item.get("summary"):
                                        st.write("Summary:", item["summary"])

                                    confidence = item.get("confidence")

                                    if confidence is not None:
                                        st.write(
                                            "Confidence:",
                                            f"{confidence:.0%}",
                                        )

                                    if item.get("previous_facts"):
                                        st.write(
                                            "Previous facts:",
                                            item["previous_facts"],
                                        )

                                    if item.get("updated_facts"):
                                        st.write(
                                            "Updated facts:",
                                            item["updated_facts"],
                                        )

                                    if item.get("message"):
                                        st.caption(item["message"])

                            st.info(
                                "Open Updates to view saved changes."
                            )

                        else:
                            st.error(f"Monitoring failed: {result.text}")

                    except requests.Timeout:
                        st.error(
                            "Monitoring timed out. Check the backend logs."
                        )

                    except requests.RequestException as error:
                        st.error(f"Monitoring API unavailable: {error}")


            st.divider()


            # --------------------------------------------------
            # REGISTER A SOURCE
            # --------------------------------------------------

            st.subheader("Registered Sources")

            if st.button(
                "Refresh Monitoring Data",
                key="refresh_monitoring",
            ):
                st.rerun()

            try:
                source_response = api_get("/monitoring/sources")

                if source_response.status_code == 200:
                    source_data = source_response.json()

                    sources = (
                        source_data if isinstance(source_data, list)
                        else source_data.get("sources", [])
                    )

                    if sources:
                        st.metric("Registered Sources", len(sources))

                        for source in sources:
                            source_id = source.get("id")

                            with st.expander(
                                source.get("title", f"Source {source_id}")
                            ):
                                st.write("URL:", source.get("url"))

                                st.write(
                                    "Status:",
                                    "Active"
                                    if source.get("is_active", True)
                                    else "Inactive",
                                )

                                st.write(
                                    "Check interval:",
                                    f"{source.get('check_interval_minutes', 'N/A')} minutes",
                                )

                                st.write(
                                    "Last checked:",
                                    format_timestamp(source.get("last_checked_at"))
                                    or "Not checked yet",
                                )

                                if source_id is not None:
                                    if st.button("Pause" if source.get("is_active") else "Resume", key=f"pause_{source_id}"):
                                        r = api_patch(f"/monitoring/sources/{source_id}", json={"is_active":not source.get("is_active")})
                                        if r.ok: st.rerun()
                                        else: st.error(r.text)
                                    confirm = st.checkbox("Confirm removal", key=f"confirm_source_{source_id}")
                                    if st.button(
                                        "Delete Source", disabled=not confirm,
                                        key=f"delete_source_{source_id}",
                                    ):
                                        try:
                                            delete_response = api_delete(
                                                f"/monitoring/sources/{source_id}"
                                            )

                                            if delete_response.status_code == 200:
                                                st.success("Source deleted.")
                                                st.rerun()
                                            else:
                                                st.error(delete_response.text)

                                        except requests.RequestException as error:
                                            st.error(str(error))

                    else:
                        st.info(
                            "No monitoring sources registered yet."
                        )

                else:
                    st.error(source_response.text)

            except requests.RequestException as error:
                st.error(
                    f"Could not load monitoring sources: {error}"
                )


            st.divider()


            # --------------------------------------------------
            # VERIFIED CHANGE NOTIFICATIONS
            # --------------------------------------------------

            with st.expander("Add monitoring source"):
                with st.form("register_monitor_source", clear_on_submit=True):

                    source_title = st.text_input(
                        "Source name",
                        placeholder="Example: University announcements",
                    )

                    source_url = st.text_input(
                        "Web page URL",
                        placeholder="https://example.com/announcements",
                    )

                    baseline_content = st.text_area(
                        "Optional baseline text (leave blank for automatic capture)",
                        placeholder=(
                            "Leave blank to capture the current webpage automatically."
                        ),
                        height=80,
                    )

                    check_interval = st.number_input(
                        "Check interval (minutes)",
                        min_value=5,
                        max_value=10080,
                        value=60,
                        step=5,
                    )

                    register_submitted = st.form_submit_button(
                        "Register Source",
                        use_container_width=True,
                    )

                    if register_submitted:

                        if not source_title.strip():
                            st.warning("Enter a source name.")

                        elif not source_url.strip():
                            st.warning("Enter a source URL.")

                        else:
                            try:
                                with st.spinner(
                                    "Registering monitoring source..."
                                ):
                                    result = api_post(
                                        "/monitoring/sources",
                                        json={
                                            "title": source_title.strip(),
                                            "url": source_url.strip(),
                                            "baseline_content": baseline_content.strip(),
                                            "check_interval_minutes": int(check_interval),
                                        },
                                    )

                                if result.status_code in (200, 201):
                                    st.success("Monitoring source registered.")
                                    st.rerun()
                                else:
                                    st.error(
                                        f"Registration failed: {result.text}"
                                    )

                            except requests.RequestException as error:
                                st.error(
                                    f"Monitoring API unavailable: {error}"
                                )


                st.divider()


                # --------------------------------------------------
                # REGISTERED SOURCES
                # --------------------------------------------------


        if page == "Updates":
            st.subheader("Verified Change Notifications")

            try:
                notification_response = api_get(
                    "/monitoring/notifications?unread_only=false&limit=50"
                )

                if notification_response.status_code == 200:
                    notification_data = notification_response.json()

                    notifications = (
                        notification_data if isinstance(notification_data, list)
                        else notification_data.get("notifications", [])
                    )

                    unread_count = sum(
                        1 for item in notifications
                        if not item.get("is_read", False)
                    )

                    col1, col2 = st.columns(2)

                    col1.metric(
                        "Total Notifications",
                        len(notifications),
                    )

                    col2.metric(
                        "Unread Notifications",
                        unread_count,
                    )

                    filter_notice = st.radio("Show", ["All", "Unread", "Read"], horizontal=True)
                    if unread_count and st.button("Mark displayed updates as read"):
                        failures = [n for n in notifications if not n.get("is_read") and not api_patch(f"/monitoring/notifications/{n['id']}/read").ok]
                        if failures: st.error("Some updates could not be marked read.")
                        else: st.rerun()
                    if notifications:
                        for notification in notifications:
                            if filter_notice != "All" and bool(notification.get("is_read")) != (filter_notice == "Read"): continue
                            notification_id = notification.get("id")
                            is_read = notification.get("is_read", False)

                            title = notification.get(
                                "source_title",
                                f"Notification {notification_id}",
                            )

                            status_label = (
                                "READ" if is_read else "UNREAD"
                            )

                            with st.expander(
                                f"{status_label} — {title} | {str(notification.get('summary') or '')[:100]}"
                            ):

                                st.caption(
                                    "Detected: " +
                                    format_timestamp(notification.get('detected_at'))
                                )

                                if notification.get("verified"):
                                    st.success("VERIFIED CHANGE")
                                else:
                                    st.warning("NOT VERIFIED")

                                confidence = notification.get("confidence")

                                if confidence is not None:
                                    st.metric(
                                        "Verification Confidence",
                                        f"{confidence:.0%}",
                                    )
                                else:
                                    st.caption(
                                        "Confidence was not stored for this older notification."
                                    )

                                st.divider()

                                st.markdown("### What changed?")

                                st.write(
                                    notification.get("summary")
                                    or "No summary available."
                                )

                                previous_facts = (
                                    notification.get("previous_facts") or []
                                )

                                updated_facts = (
                                    notification.get("updated_facts") or []
                                )

                                old_content = (
                                    notification.get("old_content") or ""
                                )

                                new_content = (
                                    notification.get("new_content") or ""
                                )

                                st.markdown("### Fact comparison")

                                col1, col2 = st.columns(2)

                                with col1:
                                    st.markdown("**PREVIOUS FACT**")

                                    if previous_facts:
                                        for fact in previous_facts:
                                            st.info(fact)
                                    else:
                                        st.info(
                                            old_content
                                            or "No previous fact stored."
                                        )

                                with col2:
                                    st.markdown("**UPDATED FACT**")

                                    if updated_facts:
                                        for fact in updated_facts:
                                            st.success(fact)
                                    else:
                                        st.success(
                                            new_content
                                            or "No updated fact stored."
                                        )

                                source_url = (
                                    notification.get("source_url")
                                    or notification.get("url")
                                )

                                if source_url:
                                    st.markdown(
                                        f"[Open monitored source]({source_url})"
                                    )

                                with st.expander(
                                    "View complete previous content"
                                ):
                                    st.write(
                                        old_content
                                        or "No previous content stored."
                                    )

                                with st.expander(
                                    "View complete updated content"
                                ):
                                    st.write(
                                        new_content
                                        or "No updated content stored."
                                    )

                                if (
                                    not is_read
                                    and notification_id is not None
                                ):
                                    if st.button(
                                        "Mark as Read",
                                        key=f"read_notification_{notification_id}",
                                    ):
                                        try:
                                            read_response = api_patch(
                                                f"/monitoring/notifications/{notification_id}/read"
                                            )

                                            if read_response.status_code == 200:
                                                st.success(
                                                    "Notification marked as read."
                                                )
                                                st.rerun()
                                            else:
                                                st.error(read_response.text)

                                        except requests.RequestException as error:
                                            st.error(str(error))

                    else:
                        st.info(
                            "No notifications yet. VERITAS will display "
                            "verified information changes here."
                        )

                else:
                    st.error(notification_response.text)

            except requests.RequestException as error:
                st.error(
                    f"Could not load notifications: {error}"
                )


            st.divider()


elif page == "Activity":


    try:
        response = api_get("/activity?limit=200")

        if response.status_code == 200:
            activity = response.json()
            summary = activity.get("summary", {})

            col1, col2, col3 = st.columns(3)

            col1.metric("Total Queries", summary.get("total", 0))
            col2.metric("Completed requests", summary.get("successful", 0))
            col3.metric("Execution errors", summary.get("failed", 0))

            st.subheader("Query History")

            history = activity.get("history", [])

            from app.ui.release_helpers import outcome
            st.caption("Execution counts include legacy records and may include earlier automated tests. They are not accuracy metrics.")
            search_activity = st.text_input("Search activity")
            kind = st.selectbox("Outcome", ["All", "Verified", "Partial", "Abstained", "Error", "Completed (legacy)"])
            history = [i for i in history if search_activity.casefold() in i['query'].casefold() and (kind == "All" or outcome(i)==kind)]
            st.download_button("Export filtered activity", json.dumps(history, indent=2), "activity.json")
            page_no = st.number_input("Page", min_value=1, max_value=max(1,(len(history)+19)//20), value=1)
            if history:
                for item in history[(page_no-1)*20:page_no*20]:
                    with st.expander(
                        f"{outcome(item)} — "
                        f"{item['query'][:70]}"
                    ):
                        st.write("Query:", item["query"])

                        st.write(
                            "Decision:",
                            item.get("decision") or "N/A",
                        )

                        duration = item.get("duration_seconds")

                        st.write(
                            "Duration:",
                            f"{duration:.2f} seconds"
                            if duration is not None else "N/A",
                        )

                        st.write("Timestamp:", item.get("created_at"))

                        if item.get("details"):
                            st.json(item["details"])

            else:
                st.info("No query activity recorded yet.")

        else:
            st.error(response.text)

    except requests.RequestException as error:
        st.error(f"Activity API unavailable: {error}")


    st.divider()


    # --------------------------------------------------
    # PROACTIVE INFORMATION MONITORING
    # --------------------------------------------------


elif page == "Research Lab":
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.ui.research_lab import render
    render(st, api_get, api_post)


elif page == "System Health":
    st.write("Backend connection:", "Online" if backend_online() else "Unavailable")
    try:
        response = api_get("/research/stats", timeout=3)
        response.raise_for_status()
        stats = response.json()
        a,b,c = st.columns(3)
        a.metric("Groq attempts", stats.get("groq_attempts",0))
        b.metric("Quota errors", stats.get("groq_429",0))
        c.metric("Cache hits", stats.get("cache_hits",0))
        a,b,c = st.columns(3)
        a.metric("Indexed answers", stats.get("answers",0))
        b.metric("Potentially stale", stats.get("stale",0))
        c.metric("Evidence links", stats.get("dependencies",0))
        st.caption("Local cumulative counts, not provider quota or token usage.")
    except requests.RequestException:
        st.warning("Research diagnostics unavailable.")
    with st.expander("Local component diagnostics"):
        try:
            r = api_get("/health/local", timeout=5); r.raise_for_status()
            for name, status in r.json().items(): st.write(name + ":", status)
        except requests.RequestException: st.warning("Local diagnostics unavailable.")
    st.caption("External provider connectivity is not independently tested. No paid or live inference checks are triggered.")
    if st.button("Inspect indexed research"):
        st.session_state.veritas_page = "Research Lab"; st.rerun()

if page != "Ask VERITAS":
    st.caption("VERITAS | Agentic RAG | FastAPI | Streamlit | LangGraph")
