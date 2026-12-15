
import streamlit as st
import requests
import os
import json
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
[data-testid="stChatMessage"] p {line-height:1.6;}
.veritas-brand {display:flex;align-items:center;gap:12px;margin-bottom:8px;}
.veritas-brand strong {font-size:1.35rem;letter-spacing:.12em;color:#242529;}
.veritas-brand small {display:block;color:#64748B;font-size:.75rem;letter-spacing:0;}
.veritas-status {font-size:.82rem;margin:8px 0;color:#166534;}
.veritas-offline {color:#B45309;}
.veritas-welcome {text-align:center;padding:2rem 0 1rem;color:#242529;}
.veritas-welcome h1 {font-size:2rem;margin:0;}
.veritas-welcome p {color:#64748B;margin-top:.6rem;}

[data-testid="stToolbar"] {visibility:hidden;}
.block-container {max-width:1400px;padding-top:1.5rem;padding-bottom:2rem;}
section[data-testid="stSidebar"] {background:#242529;color:#E5E7EB;}
section[data-testid="stSidebar"] .veritas-brand strong, section[data-testid="stSidebar"] .veritas-brand small, section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#D5D8DF !important;}
section[data-testid="stSidebar"] button {background:#34363C;color:#F5F5F7;border-color:#50535B;}
section[data-testid="stSidebar"] button[kind="primary"] {background:#525762 !important;border-color:#9299A5 !important;}
section[data-testid="stSidebar"] button p {color:#F5F5F7 !important;}
.veritas-welcome {text-align:left;padding:1rem 0 .5rem;}
[data-testid="stChatInput"] textarea {min-height:44px !important;max-height:120px !important;}
[data-testid="stChatInput"] {min-height:0 !important;}
</style>
""", unsafe_allow_html=True)

# --------------------------------------------------
# API HELPERS
# --------------------------------------------------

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


def show_evidence(evidence, index):
    title = evidence.get("title") or "Untitled source"
    source = evidence.get("source") or "Unknown"
    content = evidence.get("content") or "No content available."
    url = evidence.get("url")

    with st.expander(f"E{index} | {title}"):
        st.caption(f"Source type: {source.upper()}")

        if url:
            st.markdown(f"[Open original source]({url})")

        st.write(content)

        score = evidence.get("score")
        if isinstance(score, (int, float)):
            st.caption(f"Retrieval score: {score:.3f}")

        metadata = evidence.get("metadata")
        if metadata:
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
        "Lowest assessment score",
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


if "veritas_page" not in st.session_state:
    st.session_state.veritas_page = "Ask VERITAS"
if "chat_id" not in st.session_state:
    existing = chats.list_chats()
    st.session_state.chat_id = existing[0][0] if existing else chats.create()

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
    st.caption("CONVERSATIONS")
    search = st.text_input("Find a chat", placeholder="Search titles", label_visibility="collapsed")
    for ident, title in chats.list_chats():
        if search.casefold() not in title.casefold(): continue
        if st.button(title, key="chat_"+ident, use_container_width=True):
            st.session_state.chat_id = ident
            st.session_state.veritas_page = "Ask VERITAS"
            st.rerun()
    st.divider()
    for name in ["Ask VERITAS", "Knowledge Base", "Memory Center", "Activity", "Research Lab", "System Health"]:
        active = st.session_state.veritas_page == name
        if st.button(name, key="nav_" + name, type="primary" if active else "secondary", use_container_width=True):
            st.session_state.veritas_page = name
            st.rerun()
    st.divider()
    if backend_online():
        st.markdown('<div class="veritas-status">● Backend online</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="veritas-status veritas-offline">● Backend unavailable</div>', unsafe_allow_html=True)
    if st.button("Refresh connection", use_container_width=True):
        backend_online.clear()
        st.rerun()

page = st.session_state.veritas_page
if page != "Ask VERITAS":
    st.title(page)

if page == "Ask VERITAS":
    ident = st.session_state.chat_id
    titles = dict(chats.list_chats())
    header, alerts = st.columns([4,1])
    with header:
        st.caption("INTELLIGENCE WORKSPACE / " + titles.get(ident, "Research"))
    notifications = []
    try:
        r = api_get("/monitoring/notifications", timeout=3)
        if r.ok: notifications = r.json().get("notifications", [])
    except requests.RequestException:
        pass
    with alerts:
        with st.expander(f"Updates ({sum(not n.get('is_read') for n in notifications)})"):
            for n in notifications:
                st.write(n.get("source_title", "Source update"))
                st.write(n.get("summary", ""))
                if not n.get("is_read") and st.button("Mark read", key=f"notice_{n['id']}"):
                    r = api_patch(f"/monitoring/notifications/{n['id']}/read")
                    if r.ok: st.rerun()
            if not notifications: st.caption("No updates available.")
    with st.expander("Conversation settings"):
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
            if col.button(label, use_container_width=True):
                st.session_state[mode_key] = value
    lens = st.checkbox("Show Evidence Lens", value=True, key="lens_"+ident)
    main, side = st.columns([3,2]) if lens else (st.container(), None)
    with main:
        for turn, question, payload in history:
            result = payload.get("result", {})
            with st.container():
                st.markdown("**Research question**")
                st.write(question)
                st.markdown("**VERITAS · Research result**")
                st.write(result.get("answer", "No answer returned."))
                st.caption("Evidence assessment: " + str(result.get("answer_status", result.get("decision", "unknown"))).replace("_", " "))
                if result.get("research_id"):
                    try:
                        response = api_get("/research/status/"+result["research_id"], timeout=3)
                        if response.ok and response.json().get("stale"):
                            st.warning("Supporting evidence may have changed. Reverify before relying on this answer.")
                    except requests.RequestException:
                        st.caption("Freshness status unavailable.")
                st.download_button("Export research", json.dumps(payload, ensure_ascii=False, indent=2), file_name=f"research-{turn}.json", key=f"export_{turn}")
                st.divider()
        mode = st.selectbox("Research sources", ["auto", "documents", "web", "memory"], format_func=lambda x: {"auto":"Automatic research","documents":"Documents only","web":"Live web only","memory":"Memory only"}[x], key=mode_key)
        with st.expander("Attach and index document"):
            attachment = st.file_uploader("Document", type=["pdf", "docx", "txt"], key="attach_"+ident)
            if st.button("Index attachment", disabled=attachment is None):
                try:
                    r = api_post("/documents/upload", timeout=300, files={"file": (attachment.name, attachment.getvalue(), attachment.type or "application/octet-stream")})
                    if r.ok: st.success("Document indexed. Documents-only mode searches the knowledge base, not just this attachment.")
                    else: st.error("Indexing failed.")
                except requests.RequestException: st.error("Backend unavailable.")
        with st.form("research_input_"+ident, clear_on_submit=False):
            query = st.text_area("Research question", placeholder="What would you like to investigate?", height=90, max_chars=10000, label_visibility="collapsed")
            submitted = st.form_submit_button("Investigate", type="primary")
        if not submitted: query = None
    if side is not None:
        with side:
            st.subheader("Evidence Lens")
            if not history: st.caption("Evidence will appear after your first investigation.")
            else:
                selected = st.selectbox("Inspect research", list(reversed(range(len(history)))), format_func=lambda i: history[i][1][:70], key="inspect_"+ident)
                result = history[selected][2].get("result", {})
                verification = result.get("verification") or {}
                assessments = verification.get("assessments", [])
                evidence = collect_unique_evidence(assessments, result.get("subqueries", []))
                st.caption(f"{len(evidence)} distinct evidence items")
                for i, item in enumerate(evidence, 1):
                    show_evidence(item, i)
                urls = {evidence_key(e) for e in evidence if e.get("url")}
                for n in notifications:
                    if evidence_key({"url":n.get("source_url")}) in urls and n.get("source_url"):
                        st.warning(n.get("summary", "Source changed"))
    if query and query.strip():
        with st.chat_message("user"):
            st.write(query)
        with st.spinner("Retrieving and verifying evidence…"):
            try:
                effective=chats.contextual_query(query.strip(),history)
                response=api_post("/query",json={"query":effective,"reuse_recent":False,"source_mode":mode})
                if response.ok:
                    payload=response.json()
                    payload["_veritas_context_query"]=effective
                    chats.append(ident,query.strip(),payload)
                    st.rerun()
                else:
                    st.error("API quota reached. Try again later." if response.status_code==429 else "Research failed. Check backend logs.")
            except requests.RequestException:
                st.error("Backend unavailable. Your existing chat history is preserved.")
    st.caption("Previous turns provide context, not verified evidence. Research may use external APIs.")

elif page == "Knowledge Base":


    st.write(
        "Upload documents to make them available for retrieval."
    )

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


elif page == "Memory Center":
    section = st.radio("Memory workspace", ["Saved knowledge", "Proactive monitoring"], horizontal=True)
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

                st.divider()

                st.subheader("Add a Memory")

                st.caption(
                    "Save useful information that VERITAS can retrieve "
                    "when answering future questions."
                )

                with st.form("add_memory"):
                    content = st.text_area(
                        "Memory content",
                        placeholder="Enter information you want VERITAS to remember...",
                        height=100,
                    )

                    submitted = st.form_submit_button("Save Memory")

                    if submitted:
                        if not content.strip():
                            st.warning("Enter memory content.")

                        else:
                            result = api_post(
                                "/memories",
                                json={
                                    "content": content,
                                    "metadata": {},
                                },
                            )

                            if result.status_code == 200:
                                st.success("Memory saved successfully.")
                                st.rerun()
                            else:
                                st.error(result.text)

                st.divider()

                st.subheader("Saved Memories")

                if not memories:
                    st.info("No memories stored yet.")

                for memory in memories:
                    with st.expander(
                        f"{memory['status'].upper()} — "
                        f"{memory['created_at'][:10]}"
                    ):
                        st.write(memory["content"])
                        st.caption(f"Memory ID: {memory['id']}")

                        if memory["status"] == "active":
                            if st.button(
                                "Delete Memory",
                                key=f"delete_{memory['id']}",
                            ):
                                result = api_delete(
                                    f"/memories/{memory['id']}"
                                )

                                if result.status_code == 200:
                                    st.success("Memory deleted.")
                                    st.rerun()
                                else:
                                    st.error(result.text)

            else:
                st.error(response.text)

        except requests.RequestException as error:
            st.error(f"Memory API unavailable: {error}")


        st.divider()


        # --------------------------------------------------
        # ACTIVITY MONITORING
        # --------------------------------------------------


    else:


        st.write(
            "Monitor web pages for meaningful information changes. "
            "VERITAS detects changes, verifies them with Groq, "
            "and stores verified notifications."
        )


        # --------------------------------------------------
        # MANUAL CHECK NOW
        # --------------------------------------------------

        st.subheader("Run Monitoring")

        if st.button("Check Now", use_container_width=True):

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
                            "Refresh the notification list below to view saved changes."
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

        st.subheader("Register a Source")

        with st.form("register_monitor_source"):

            source_title = st.text_input(
                "Source name",
                placeholder="Example: University announcements",
            )

            source_url = st.text_input(
                "Web page URL",
                placeholder="https://example.com/announcements",
            )

            baseline_content = st.text_area(
                "Current page content (baseline)",
                placeholder=(
                    "Paste the current page text that VERITAS "
                    "should compare against."
                ),
                height=150,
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

                elif not baseline_content.strip():
                    st.warning("Enter the current page content.")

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
                                source.get("last_checked_at")
                                or "Not checked yet",
                            )

                            if source_id is not None:
                                if st.button(
                                    "Delete Source",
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

                if notifications:

                    for notification in notifications:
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
                            f"{status_label} — {title}"
                        ):

                            st.caption(
                                f"Detected: "
                                f"{notification.get('detected_at', 'N/A')}"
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
        response = api_get("/activity?limit=50")

        if response.status_code == 200:
            activity = response.json()
            summary = activity.get("summary", {})

            col1, col2, col3 = st.columns(3)

            col1.metric("Total Queries", summary.get("total", 0))
            col2.metric("Successful", summary.get("successful", 0))
            col3.metric("Failed", summary.get("failed", 0))

            st.subheader("Query History")

            history = activity.get("history", [])

            if history:
                for item in history:
                    with st.expander(
                        f"{item['status'].upper()} — "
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
    st.caption("Connection status only; individual services are not independently tested here.")

if page != "Ask VERITAS":
    st.caption("VERITAS | Agentic RAG | FastAPI | Streamlit | LangGraph")
