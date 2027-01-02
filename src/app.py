import re
import uuid
from pathlib import Path

import chromadb
import streamlit as st

from answer import MODEL, SYSTEM_PROMPT, TOP_K, load_client
from ingest import load_pdf, process_pages

ICON = Path(__file__).resolve().parent.parent / "assets" / "safha_icon.png"
LOGO = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjQwIDQwIDE3NiAxNzYiPjxwYXRoIGQ9Ik01MiA2NkwxMDQgNDZWMTkwTDUyIDIxMFoiIGZpbGw9IiNiNzljZmYiLz48cGF0aCBkPSJNMTA0IDQ2TDE1MiA2NlYyMTBMMTA0IDE5MFoiIGZpbGw9IiM0ZjJlZTAiLz48cGF0aCBkPSJNMTUyIDY2TDIwNCA0NlYxOTBMMTUyIDIxMFoiIGZpbGw9IiM4YjZjZjYiLz48L3N2Zz4="
MAX_STUDY_CHARS = 12000
TOOLS = {
    "Summary": "Write a short summary as bullet points.",
    "MCQs": "Write 5 multiple choice questions with options A to D. Put an answer key at the end.",
    "Flashcards": "Write 8 flashcards as a numbered list with Q and A on separate lines.",
}
STYLE = """
<style>
.stApp {background: #0b0b10; color: #ececf1;}
header[data-testid="stHeader"] {background: transparent;}
section[data-testid="stSidebar"] {background: #121219; border-right: 1px solid #25252f;}
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3 {color: #ececf1;}
.hero {padding: 1.6rem 2rem; border-radius: 18px; margin-bottom: 1.5rem;
       background: linear-gradient(135deg, #1b1730, #121219); border: 1px solid #332b5c;}
.brand {display: flex; align-items: center; gap: 0.8rem; font-size: 2rem; font-weight: 700;}
.brand span {color: #9d85ff;}
[data-testid="stChatMessage"], [data-testid="stFileUploaderDropzone"],
[data-testid="stExpander"] {background: #16161f; border: 1px solid #25252f; border-radius: 14px;}
[data-testid="stBottom"] > div {background: #0b0b10;}
[data-testid="stChatInput"] > div {background: #16161f;}
[data-testid="stChatInput"] textarea {color: #ececf1;}
.stButton button, [data-testid="stFileUploaderDropzone"] button {
       background: #7c5cff; color: white; border: none; border-radius: 10px;}
</style>
"""


def build_index(uploaded_file):
    """Read the PDF and store its chunks in a private in memory collection."""
    print("Building index...")
    chunks = process_pages(load_pdf(uploaded_file))
    if not chunks:
        return [], None
    client = chromadb.EphemeralClient()
    old = st.session_state.get("collection")
    if old is not None:
        client.delete_collection(old.name)
    collection = client.create_collection(
        f"session_{uuid.uuid4().hex}", metadata={"hnsw:space": "cosine"}
    )
    collection.add(
        ids=[str(c["id"]) for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[{"page": c["page"]} for c in chunks],
    )
    return chunks, collection


def ask_model(client, system, prompt):
    """Send one request to the model and return its text."""
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0.2,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content


def to_context(sources):
    """Join sources into the notes text given to the model."""
    return "\n\n".join(f"[page {page}] {text}" for page, text in sources)


def get_answer(client, question):
    """Answer a question from the closest chunks."""
    collection = st.session_state.collection
    results = collection.query(
        query_texts=[question], n_results=min(TOP_K, collection.count())
    )
    sources = [
        (meta["page"], text)
        for meta, text in zip(results["metadatas"][0], results["documents"][0])
    ]
    answer = ask_model(
        client, SYSTEM_PROMPT, f"Notes:\n{to_context(sources)}\n\nQuestion: {question}"
    )
    cited = {int(n) for n in re.findall(r"pages?\s*(\d+)", answer, re.IGNORECASE)}
    return answer, [s for s in sources if s[0] in cited]


def run_tool(client, name):
    """Create a summary, MCQs or flashcards from the start of the document."""
    sources, used = [], 0
    for chunk in st.session_state.chunks:
        if used + len(chunk["text"]) > MAX_STUDY_CHARS:
            break
        sources.append((chunk["page"], chunk["text"]))
        used += len(chunk["text"])
    system = "Use ONLY the notes given. Cite pages like (page 2). Answer in English."
    answer = ask_model(client, system, f"{TOOLS[name]}\n\nNotes:\n{to_context(sources)}")
    if len(sources) < len(st.session_state.chunks):
        answer += "\n\n*This document is long, so only its first part was used.*"
    return answer, []


def show_message(message):
    """Draw one chat message with its sources."""
    with st.chat_message(message["role"]):
        st.markdown(message["text"])
        if message.get("sources"):
            with st.expander("View sources"):
                for page, text in message["sources"]:
                    st.markdown(f"**Page {page}**")
                    st.caption(text)


def main():
    """Show the sidebar, chat history, study tools and question box."""
    st.set_page_config(page_title="Safha AI", page_icon=str(ICON) if ICON.exists() else "📄")
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown(
        f'<div class="hero"><div class="brand"><img src="{LOGO}" width="46" alt="logo">'
        "<div>Safha <span>AI</span></div></div>"
        "<p>Every answer, with its page. Upload your notes and ask.</p></div>",
        unsafe_allow_html=True,
    )

    client = load_client()
    if client is None:
        st.error("GROQ_API_KEY is missing.")
        return

    with st.sidebar:
        st.header("Your notes")
        uploaded_file = st.file_uploader("Upload a PDF", type="pdf")
        tool = None
        if uploaded_file is not None:
            st.subheader("Study tools")
            for name in TOOLS:
                if st.button(name, use_container_width=True):
                    tool = name
            if st.button("Clear chat", use_container_width=True):
                st.session_state.messages = []

    if uploaded_file is None:
        st.session_state.pop("file_id", None)
        st.info("Upload a PDF from the sidebar to get started.")
        return

    try:
        if st.session_state.get("file_id") != uploaded_file.file_id:
            with st.spinner("Reading your notes..."):
                chunks, collection = build_index(uploaded_file)
            st.session_state.chunks = chunks
            st.session_state.collection = collection
            st.session_state.file_id = uploaded_file.file_id
            st.session_state.messages = []

        if st.session_state.collection is None:
            st.warning("No text found. The PDF may be scanned.")
            return

        for message in st.session_state.messages:
            show_message(message)

        question = st.chat_input("Ask a question about your notes")
        if question or tool:
            user_message = {"role": "user", "text": question or f"Make {tool}"}
            show_message(user_message)
            with st.spinner("Thinking..."):
                if question:
                    answer, sources = get_answer(client, question)
                else:
                    answer, sources = run_tool(client, tool)
            reply = {"role": "assistant", "text": answer, "sources": sources}
            show_message(reply)
            st.session_state.messages += [user_message, reply]
    except Exception as error:
        print(f"Error: {error}")
        st.error("Something went wrong. Please wait a minute and try again.")


if __name__ == "__main__":
    main()
