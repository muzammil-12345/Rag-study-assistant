import io
import sys
import uuid
from pathlib import Path

import chromadb
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from answer import MODEL, SYSTEM_PROMPT, TOP_K, load_client  # noqa: E402
from ingest import load_pdf, process_pages  # noqa: E402
from search import DB_PATH  # noqa: E402

PREFIX = "doc_"
MAX_BYTES = 10 * 1024 * 1024

app = FastAPI(title="Safha AI API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
database = chromadb.PersistentClient(path=str(DB_PATH))


class ChatRequest(BaseModel):
    """A question about one uploaded document."""

    document_id: str
    question: str = Field(min_length=1, max_length=1000)


def get_collection(document_id):
    """Return the collection of a document or raise 404."""
    try:
        return database.get_collection(PREFIX + document_id)
    except Exception as error:
        print(f"Document lookup failed: {error}")
        raise HTTPException(404, "Document not found.")


def describe(collection):
    """Build the public details of a document."""
    return {
        "id": collection.name.removeprefix(PREFIX),
        "name": collection.metadata["name"],
        "size": collection.metadata["size"],
        "chunks": collection.count(),
        "status": "ready",
    }


@app.get("/health")
def health():
    """Report that the server is running."""
    return {"status": "ok"}


@app.get("/documents")
def list_documents():
    """List all uploaded documents."""
    names = [getattr(item, "name", item) for item in database.list_collections()]
    return [
        describe(database.get_collection(name))
        for name in names
        if name.startswith(PREFIX)
    ]


@app.post("/documents", status_code=201)
def upload_document(file: UploadFile = File(...)):
    """Index an uploaded PDF in its own collection."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported.")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 10 MB.")

    print(f"Indexing {file.filename}...")
    chunks = process_pages(load_pdf(io.BytesIO(data)))
    if not chunks:
        raise HTTPException(422, "No text found. The PDF may be scanned or broken.")

    collection = database.create_collection(
        PREFIX + uuid.uuid4().hex,
        metadata={"hnsw:space": "cosine", "name": file.filename, "size": len(data)},
    )
    try:
        collection.add(
            ids=[str(chunk["id"]) for chunk in chunks],
            documents=[chunk["text"] for chunk in chunks],
            metadatas=[{"page": chunk["page"]} for chunk in chunks],
        )
    except Exception as error:
        print(f"Indexing failed: {error}")
        database.delete_collection(collection.name)
        raise HTTPException(500, "Indexing failed.")
    return describe(collection)


@app.delete("/documents/{document_id}")
def delete_document(document_id: str):
    """Delete a document and its chunks."""
    database.delete_collection(get_collection(document_id).name)
    return {"deleted": document_id}


@app.post("/chat")
def chat(request: ChatRequest):
    """Answer a question and return the source chunks."""
    collection = get_collection(request.document_id)
    client = load_client()
    if client is None:
        raise HTTPException(500, "GROQ_API_KEY is missing.")

    results = collection.query(
        query_texts=[request.question], n_results=min(TOP_K, collection.count())
    )
    sources = [
        {"page": meta["page"], "text": text}
        for meta, text in zip(results["metadatas"][0], results["documents"][0])
    ]
    context = "\n\n".join(f"[page {s['page']}] {s['text']}" for s in sources)
    try:
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Notes:\n{context}\n\nQuestion: {request.question}",
                },
            ],
        )
    except Exception as error:
        print(f"Model call failed: {error}")
        raise HTTPException(502, "The AI model did not respond. Try again.")
    return {"answer": response.choices[0].message.content, "sources": sources}
