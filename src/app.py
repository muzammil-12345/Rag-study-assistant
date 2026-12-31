from pathlib import Path

import streamlit as st

from answer import MODEL, SYSTEM_PROMPT, TOP_K, load_client
from ingest import load_pdf, process_pages
from search import save_to_database

STYLE = """
<style>
.stApp {background: #0b0b10; color: #ececf1;}
header[data-testid="stHeader"] {background: transparent;}
section[data-testid="stSidebar"] {background: #121219; border-right: 1px solid #25252f;}
.stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3 {color: #ececf1;}
.hero {padding: 1.6rem 2rem; border-radius: 18px; margin-bottom: 1.5rem;
       background: linear-gradient(135deg, #1b1730, #121219); border: 1px solid #332b5c;}
.brand {display: flex; align-items: center; gap: 0.8rem;}
.logo {background: #7c5cff; border-radius: 12px; width: 46px; height: 46px; display: grid;
       place-items: center; font-size: 1.6rem; font-weight: 700; color: white;}
.name {font-size: 2rem; font-weight: 700;}
.name span {color: #9d85ff;}
.tag {margin-top: 0.6rem; color: #a5a5b5;}
[data-testid="stChatMessage"], [data-testid="stFileUploaderDropzone"],
[data-testid="stExpander"] {background: #16161f; border: 1px solid #25252f; border-radius: 14px;}
[data-testid="stBottom"] > div {background: #0b0b10;}
[data-testid="stChatInput"] textarea {color: #ececf1;}
[data-testid="stChatInput"] > div {background: #16161f;}
.stButton button, [data-testid="stFileUploaderDropzone"] button {
       background: #7c5cff; color: white; border: none; border-radius: 10px;}
</style>
"""


def build_index(uploaded_file):
    """Read the uploaded PDF, chunk it and store it in the database."""
    print("Building index...")
    chunks = process_pages(load_pdf(uploaded_file))
    if not chunks:
        return None
    return save_to_database(chunks)


def get_answer(client, collection, question):
    """Return the model answer and the chunks that were searched."""
    results = collection.query(
        query_texts=[question], n_results=min(TOP_K, collection.count())
    )
    sources = [
        (meta["page"], text)
        for meta, text in zip(results["metadatas"][0], results["documents"][0])
    ]
    context = "\n\n".join(f"[page {page}] {text}" for page, text in sources)
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Notes:\n{context}\n\nQuestion: {question}"},
        ],
    )
    return response.choices[0].message.content, sources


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
    """Show the sidebar, chat history and question box."""
    st.set_page_config(page_title="Safha AI", page_icon=str(Path(__file__).resolve().parent.parent / "assets" / "safha_icon.png"))
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown(
        '<div class="hero"><div class="brand"><img src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNTYgMjU2IiB3aWR0aD0iNTEyIiBoZWlnaHQ9IjUxMiI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJnIiB4MT0iMCIgeTE9IjAiIHgyPSIxIiB5Mj0iMSI+PHN0b3Agb2Zmc2V0PSIwIiBzdG9wLWNvbG9yPSIjYjc5Y2ZmIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjNGYyZWUwIi8+PC9saW5lYXJHcmFkaWVudD48L2RlZnM+PHJlY3Qgd2lkdGg9IjI1NiIgaGVpZ2h0PSIyNTYiIHJ4PSI1NiIgZmlsbD0iIzBiMGIxMCIvPjxwYXRoIGQ9Ik01MiA2NkwxMDQgNDZWMTkwTDUyIDIxMFoiIGZpbGw9IiNiNzljZmYiLz48cGF0aCBkPSJNMTA0IDQ2TDE1MiA2NlYyMTBMMTA0IDE5MFoiIGZpbGw9IiM0ZjJlZTAiLz48cGF0aCBkPSJNMTUyIDY2TDIwNCA0NlYxOTBMMTUyIDIxMFoiIGZpbGw9InVybCgjZykiLz48L3N2Zz4=" width="52" alt="logo">'
        '<div class="name">Safha <span>AI</span></div></div>'
        '<div class="tag">Every answer, with its page. Upload your notes and ask.</div></div>',
        unsafe_allow_html=True,
    )

    client = load_client()
    if client is None:
        st.error("GROQ_API_KEY is missing in the .env file.")
        return

    with st.sidebar:
        st.header("Your notes")
        uploaded_file = st.file_uploader("Upload a PDF", type="pdf")
        if st.button("Clear chat", use_container_width=True):
            st.session_state.messages = []

    if uploaded_file is None:
        st.session_state.pop("file_id", None)
        st.info("Upload a PDF from the sidebar to get started.")
        return

    try:
        if st.session_state.get("file_id") != uploaded_file.file_id:
            with st.spinner("Reading your notes..."):
                st.session_state.collection = build_index(uploaded_file)
            st.session_state.file_id = uploaded_file.file_id
            st.session_state.messages = []

        collection = st.session_state.collection
        if collection is None:
            st.warning("No text found. The PDF may be scanned.")
            return
        st.sidebar.success(f"Ready: {collection.count()} chunks indexed")

        for message in st.session_state.messages:
            show_message(message)

        question = st.chat_input("Ask a question about your notes")
        if question:
            user_message = {"role": "user", "text": question}
            show_message(user_message)
            with st.spinner("Thinking..."):
                answer, sources = get_answer(client, collection, question)
            reply = {"role": "assistant", "text": answer, "sources": sources}
            show_message(reply)
            st.session_state.messages += [user_message, reply]
    except Exception as error:
        print(f"Error: {error}")
        st.error(f"Something went wrong: {error}")


if __name__ == "__main__":
    main()