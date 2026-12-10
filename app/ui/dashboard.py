
import streamlit as st
import requests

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


def api_get(endpoint, timeout=15):
    return requests.get(f"{API_URL}{endpoint}", timeout=timeout)


def api_post(endpoint, timeout=180, **kwargs):
    return requests.post(
        f"{API_URL}{endpoint}",
        timeout=timeout,
        **kwargs,
    )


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


def show_query_result(data):
    result = data.get("result", data)

    if not isinstance(result, dict):
        st.write(result)
        return

    decision = result.get("decision", "unknown")
    verification = result.get("verification") or {}
    assessments = verification.get("assessments") or []

    st.divider()
    st.subheader("VERITAS Result")

    if decision == "answer":
        st.success("Evidence verification passed")
    elif decision == "answer_with_gaps":
        st.warning("Partial answer: some aspects remain unverified.")
    elif decision == "abstain":
        st.error("VERITAS could not verify a sufficiently supported answer.")
    else:
        st.info(f"Decision: {decision}")

    original_query = result.get("original_query")
    if original_query:
        st.caption(f"Question: {original_query}")

    # ANSWER
    st.subheader("Answer")

    answer = result.get("answer")
    answer_status = result.get("answer_status")

    if answer and answer_status == "verified":
        st.success("Verified answer")
        st.markdown(
            '<div class="veritas-answer">',
            unsafe_allow_html=True,
        )
        st.write(answer)
        st.markdown("</div>", unsafe_allow_html=True)

    elif answer and answer_status == "partially_verified":
        st.warning("Partially verified answer")
        st.markdown(
            '<div class="veritas-answer">',
            unsafe_allow_html=True,
        )
        st.write(answer)
        st.markdown("</div>", unsafe_allow_html=True)

    else:
        st.error(
            answer or
            "No sufficiently supported answer could be generated."
        )

    verified_claims = result.get("verified_claims") or []

    if verified_claims:
        st.caption(
            f"{len(verified_claims)} verified claim(s) included."
        )

    # UNRESOLVED ASPECTS
    unresolved = result.get("unresolved_aspects") or []

    if unresolved:
        st.subheader("Unresolved Aspects")

        for item in unresolved:
            if isinstance(item, dict):
                query = item.get("query", "Unspecified query")
                aspect = item.get("aspect", "Unspecified aspect")

                st.markdown(f"**Query:** {query}")
                st.markdown(f"- {aspect}")
            else:
                st.markdown(f"- {item}")

    # METRICS
    confidence_values = [
        item.get("confidence")
        for item in assessments
        if isinstance(item.get("confidence"), (int, float))
    ]

    total_evidence = result.get("total_evidence", 0)
    retries = result.get("retries_used", 0)

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Verification confidence",
        f"{max(confidence_values):.0%}"
        if confidence_values else "N/A",
    )
    col2.metric("Evidence retrieved", total_evidence)
    col3.metric("Retries used", retries)

    message = verification.get("message")
    if message:
        st.caption(message)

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
                    "Sufficient" if assessment.get("sufficient")
                    else "Insufficient",
                )

                confidence = assessment.get("confidence")
                if confidence is not None:
                    st.write(f"Confidence: {confidence:.0%}")

                reasoning = assessment.get("reasoning")
                if reasoning:
                    st.write(reasoning)

                claims = assessment.get("supported_claims") or []
                if claims:
                    st.markdown("**Supported claims**")
                    for claim in claims:
                        st.markdown(f"- {claim}")

                unsupported = assessment.get("unsupported_aspects") or []
                if unsupported:
                    st.markdown("**Unresolved aspects**")
                    for aspect in unsupported:
                        st.markdown(f"- {aspect}")

                evidence_ids = assessment.get(
                    "supporting_evidence_ids", []
                )
                if evidence_ids:
                    st.caption(
                        "Supporting evidence IDs: "
                        + ", ".join(evidence_ids)
                    )
    else:
        st.info("No detailed verification assessments were returned.")

    # EVIDENCE
    st.divider()
    st.subheader("Evidence")

    all_evidence = []
    seen = set()

    def add_evidence(items):
        for item in items or []:
            evidence_id = item.get("evidence_id") or item.get("id")
            key = evidence_id or (
                item.get("url"),
                item.get("title"),
                item.get("content"),
            )

            if key not in seen:
                seen.add(key)
                all_evidence.append(item)

    for assessment in assessments:
        add_evidence(assessment.get("evidence", []))

    for subquery in result.get("subqueries", []) or []:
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

        add_evidence(subquery.get("evidence", []))

    if all_evidence:
        for index, evidence in enumerate(all_evidence, start=1):
            show_evidence(evidence, index)
    else:
        st.info("No evidence details were returned.")

    with st.expander("Technical details — raw response"):
        st.json(result)


# HEADER
st.title("VERITAS")
st.caption(
    "Truth-Grounded Agentic RAG with Live Retrieval and Persistent Memory"
)


# SIDEBAR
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


# QUERY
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


# DOCUMENTS
st.header("Knowledge Base")
st.write("Upload documents to make them available for retrieval.")

uploaded_file = st.file_uploader(
    "Choose a document",
    type=["pdf", "docx", "txt"],
)

if st.button("Upload and Index Document", use_container_width=True):
    if uploaded_file is None:
        st.warning("Select a document first.")
    else:
        with st.spinner("Extracting, embedding and indexing..."):
            try:
                response = requests.post(
                    f"{API_URL}/documents/upload",
                    files={
                        "file": (
                            uploaded_file.name,
                            uploaded_file.getvalue(),
                            uploaded_file.type or "application/octet-stream",
                        )
                    },
                    timeout=300,
                )

                if response.status_code == 200:
                    data = response.json()
                    st.success("Document indexed successfully!")
                    st.write("Filename:", data.get("file_name"))
                    st.write("Chunks created:", data.get("chunks_created"))
                else:
                    st.error(response.text)

            except requests.RequestException as error:
                st.error(str(error))


st.divider()


# MEMORY MANAGEMENT
st.header("Episodic Memory")

try:
    response = api_get("/memories")

    if response.status_code == 200:
        memory_data = response.json()
        memories = memory_data.get("memories", [])

        col1, col2 = st.columns(2)
        col1.metric("Active Memories", memory_data.get("active_count", 0))
        col2.metric("Total Memories", memory_data.get("total_count", 0))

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
                        json={"content": content, "metadata": {}},
                    )

                    if result.status_code == 200:
                        st.success(
                            f"Memory operation: {result.json().get('status')}"
                        )
                        st.rerun()
                    else:
                        st.error(result.text)

        st.subheader("Saved Memories")

        if not memories:
            st.info("No memories stored yet.")

        for memory in memories:
            with st.expander(
                f"{memory['status'].upper()} — {memory['created_at'][:10]}"
            ):
                st.write(memory["content"])
                st.caption(memory["id"])

                if memory["status"] == "active":
                    if st.button(
                        "Delete Memory",
                        key=f"delete_{memory['id']}",
                    ):
                        result = requests.delete(
                            f"{API_URL}/memories/{memory['id']}",
                            timeout=15,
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


# ACTIVITY MONITORING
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
                    f"{item['status'].upper()} — {item['query'][:70]}"
                ):
                    st.write("Query:", item["query"])
                    st.write("Decision:", item.get("decision") or "N/A")

                    duration = item.get("duration_seconds")
                    st.write(
                        "Duration:",
                        f"{duration:.2f} seconds"
                        if duration is not None
                        else "N/A",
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
st.caption("VERITAS | Agentic RAG | FastAPI | Streamlit | LangGraph")
