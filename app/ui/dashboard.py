
import streamlit as st
import requests
from urllib.parse import urlsplit, urlunsplit

API_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="VERITAS",
    page_icon="V",
    layout="wide",
)

st.markdown("""
<style>
.stApp {
    background: #ffffff;
    color: #111111;
}
h1, h2, h3, h4, p, label, span {
    color: #111111;
}
section[data-testid="stSidebar"] {
    background: #f5f5f5;
    border-right: 1px solid #dddddd;
}
.stButton > button,
.stFormSubmitButton > button {
    background: #111111;
    color: #ffffff;
    border: 1px solid #111111;
    border-radius: 5px;
}
.stButton > button:hover,
.stFormSubmitButton > button:hover {
    background: #333333;
    color: #ffffff;
    border-color: #333333;
}
textarea, input {
    border: 1px solid #cccccc !important;
}
div[data-testid="stMetric"] {
    background: #f7f7f7;
    border: 1px solid #e5e5e5;
    padding: 14px;
    border-radius: 6px;
}
.veritas-answer {
    background: #f8f8f8;
    border: 1px solid #dddddd;
    border-left: 4px solid #111111;
    border-radius: 6px;
    padding: 20px;
    margin: 12px 0;
}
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

    # Assessment evidence is collected first.
    for assessment in assessments:
        add(assessment.get("evidence", []))

    # Retrieval evidence is added only if it is not already present.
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

    st.divider()
    st.subheader("VERITAS Result")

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

    original_query = result.get("original_query")
    if original_query:
        st.caption(f"Question: {original_query}")

    st.subheader("Answer")

    answer = result.get("answer")
    answer_status = result.get("answer_status")

    if answer and answer_status == "verified":
        st.success("Verified answer")
        st.markdown(
            f'<div class="veritas-answer">{answer}</div>',
            unsafe_allow_html=True,
        )

    elif answer and answer_status == "partially_verified":
        st.warning("Partially verified answer")
        st.markdown(
            f'<div class="veritas-answer">{answer}</div>',
            unsafe_allow_html=True,
        )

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
        "Verification confidence",
        f"{max(confidence_values):.0%}"
        if confidence_values else "N/A",
    )

    # Count the actual unique evidence displayed below.
    col2.metric(
        "Unique Evidence Retrieved",
        len(all_evidence),
    )

    col3.metric(
        "Retries used",
        result.get("retries_used", 0),
    )

    message = verification.get("message")
    if message:
        st.caption(message)

    # --------------------------------------------------
    # VERIFICATION DETAILS
    # --------------------------------------------------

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

    # --------------------------------------------------
    # RETRIEVAL PLAN
    # --------------------------------------------------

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

    # --------------------------------------------------
    # UNIQUE EVIDENCE
    # --------------------------------------------------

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

st.title("VERITAS")

st.caption(
    "Truth-Grounded Agentic RAG with Live Retrieval and Persistent Memory"
)

with st.sidebar:
    st.header("VERITAS")
    st.caption("Agentic Retrieval System")
    st.divider()

    try:
        health = api_get("/health", timeout=5)

        if health.status_code == 200:
            st.success("Backend Online")
        else:
            st.error("Backend Unavailable")

    except requests.RequestException:
        st.error("Backend Offline")

    st.divider()
    st.caption("Documents: PDF, DOCX, TXT")
    st.caption("Maximum upload: 10 MB")
    st.caption("Interface: Minimal black and white")


# --------------------------------------------------
# QUERY
# --------------------------------------------------

st.header("Ask VERITAS")

query = st.text_area(
    "Enter your question",
    placeholder="Ask about your documents or current information...",
    height=110,
)

if st.button("Submit Query", use_container_width=True):

    if not query.strip():
        st.warning("Please enter a question.")

    else:
        with st.spinner(
            "VERITAS is planning, retrieving and verifying evidence..."
        ):
            try:
                response = api_post(
                    "/query",
                    json={"query": query.strip()},
                )

                if response.status_code == 200:
                    st.success("Query completed successfully.")
                    show_query_result(response.json())
                else:
                    st.error(
                        f"Query failed ({response.status_code}): "
                        f"{response.text}"
                    )

            except requests.Timeout:
                st.error("The query timed out. Please try again.")

            except requests.RequestException as error:
                st.error(f"Connection failed: {error}")


st.divider()


# --------------------------------------------------
# DOCUMENTS
# --------------------------------------------------

st.header("Knowledge Base")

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
# EPISODIC MEMORY
# --------------------------------------------------

st.header("Episodic Memory")

try:
    response = api_get("/memories")

    if response.status_code == 200:
        memory_data = response.json()
        memories = memory_data.get("memories", [])

        col1, col2 = st.columns(2)

        col1.metric(
            "Active Memories",
            memory_data.get("active_count", 0),
        )

        col2.metric(
            "Total Memories",
            memory_data.get("total_count", 0),
        )

        st.subheader("Add Memory")

        with st.form("add_memory"):
            content = st.text_area("Memory content")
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
                        st.success(
                            "Memory operation: "
                            f"{result.json().get('status')}"
                        )
                        st.rerun()
                    else:
                        st.error(result.text)

        st.subheader("Saved Memories")

        if not memories:
            st.info("No memories stored yet.")

        for memory in memories:
            with st.expander(
                f"{memory['status'].upper()} — "
                f"{memory['created_at'][:10]}"
            ):
                st.write(memory["content"])
                st.caption(memory["id"])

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

st.header("Activity Monitoring")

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

st.header("Proactive Information Monitoring")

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

st.caption(
    "VERITAS | Agentic RAG | FastAPI | Streamlit | LangGraph"
)
