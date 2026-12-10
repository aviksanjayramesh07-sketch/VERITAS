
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
.stApp { background: #fff; color: #111; }
h1, h2, h3, p, label { color: #111 !important; }
section[data-testid="stSidebar"] {
    background: #f5f5f5;
    border-right: 1px solid #ddd;
}
.stButton > button {
    background: #111;
    color: white;
    border: 1px solid #111;
    border-radius: 5px;
}
.stButton > button:hover { background: #333; color: white; }
textarea, input { border: 1px solid #ccc !important; }
</style>
""", unsafe_allow_html=True)


def api_get(endpoint, timeout=15):
    return requests.get(f"{API_URL}{endpoint}", timeout=timeout)


def api_post(endpoint, **kwargs):
    return requests.post(f"{API_URL}{endpoint}", timeout=180, **kwargs)


st.title("VERITAS")
st.caption("Truth-Grounded Agentic RAG with Live Retrieval and Persistent Memory")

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


# QUERY
st.header("Ask VERITAS")

query = st.text_area(
    "Enter your question",
    placeholder="Ask about your documents or current information...",
    height=120,
)

if st.button("Submit Query", use_container_width=True):
    if not query.strip():
        st.warning("Please enter a question.")
    else:
        with st.spinner("VERITAS is processing..."):
            try:
                response = api_post(
                    "/query",
                    json={"query": query},
                )

                if response.status_code == 200:
                    data = response.json()
                    st.success("Query completed")
                    st.write("Decision:", data["decision"])
                    st.json(data["result"])
                else:
                    st.error(
                        f"Query failed ({response.status_code}): "
                        f"{response.text}"
                    )
            except requests.RequestException as error:
                st.error(f"Connection failed: {error}")


st.divider()


# DOCUMENTS
st.header("Knowledge Base")
st.write("Upload documents to VERITAS.")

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
                    st.write("Filename:", data["file_name"])
                    st.write("Chunks created:", data["chunks_created"])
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
        memories = memory_data["memories"]

        col1, col2 = st.columns(2)
        col1.metric("Active Memories", memory_data["active_count"])
        col2.metric("Total Memories", memory_data["total_count"])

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
                            f"Memory operation: {result.json()['status']}"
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
        summary = activity["summary"]

        col1, col2, col3 = st.columns(3)
        col1.metric("Total Queries", summary["total"])
        col2.metric("Successful", summary["successful"])
        col3.metric("Failed", summary["failed"])

        st.subheader("Query History")

        history = activity["history"]

        if history:
            for item in history:
                with st.expander(
                    f"{item['status'].upper()} — {item['query'][:70]}"
                ):
                    st.write("Query:", item["query"])
                    st.write("Decision:", item["decision"] or "N/A")
                    st.write(
                        "Duration:",
                        f"{item['duration_seconds']:.2f} seconds"
                        if item["duration_seconds"] is not None
                        else "N/A",
                    )
                    st.write("Timestamp:", item["created_at"])

                    if item["details"]:
                        st.json(item["details"])
        else:
            st.info("No query activity recorded yet.")
    else:
        st.error(response.text)

except requests.RequestException as error:
    st.error(f"Activity API unavailable: {error}")


st.divider()
st.caption("VERITAS | Agentic RAG | FastAPI | Streamlit | LangGraph")
