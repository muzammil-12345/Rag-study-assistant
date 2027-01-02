import uuid

import chromadb
import streamlit as st

from answer import MODEL, SYSTEM_PROMPT, TOP_K, load_client
from ingest import load_pdf, process_pages


def new_collection(chunks):
    """Create a private in memory collection for this visitor."""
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
    return collection


def build_index(uploaded_file):
    """Read the uploaded PDF, chunk it and store it in the database."""
    print("Building index...")
    chunks = process_pages(load_pdf(uploaded_file))
    if not chunks:
        return None
    return new_collection(chunks)


def get_answer(client, collection, question):
    """Return the model answer and the pages that were searched."""
    results = collection.query(
        query_texts=[question], n_results=min(TOP_K, collection.count())
    )
    documents = results["documents"][0]
    pages = [meta["page"] for meta in results["metadatas"][0]]
    context = "\n\n".join(
        f"[page {page}] {text}" for page, text in zip(pages, documents)
    )
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Notes:\n{context}\n\nQuestion: {question}"},
        ],
    )
    return response.choices[0].message.content, sorted(set(pages))


def main():
    """Show the upload box, question box and answer."""
    st.title("RAG Study Assistant")
    st.write("Upload your notes and ask questions about them.")

    client = load_client()
    if client is None:
        st.error("GROQ_API_KEY is missing in the .env file.")
        return

    uploaded_file = st.file_uploader("Upload a PDF", type="pdf")
    if uploaded_file is None:
        st.session_state.pop("file_id", None)
        return

    try:
        if st.session_state.get("file_id") != uploaded_file.file_id:
            with st.spinner("Reading your notes..."):
                st.session_state.collection = build_index(uploaded_file)
            st.session_state.file_id = uploaded_file.file_id

        collection = st.session_state.collection
        if collection is None:
            st.warning("No text found. The PDF may be scanned.")
            return

        question = st.text_input("Ask a question")
        if question:
            with st.spinner("Thinking..."):
                answer, pages = get_answer(client, collection, question)
            st.markdown(answer)
            st.caption(f"Searched pages: {', '.join(map(str, pages))}")
    except Exception as error:
        print(f"Error: {error}")
        st.error(f"Something went wrong: {error}")


if __name__ == "__main__":
    main()
