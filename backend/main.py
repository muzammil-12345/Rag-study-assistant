import io
import os
import sys
import uuid
from pathlib import Path

import chromadb
from docx import Document
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from answer import MODEL, SYSTEM_PROMPT, TOP_K, load_client  # noqa: E402
from ingest import load_pdf, process_pages  # noqa: E402
from search import DB_PATH  # noqa: E402

PREFIX = "doc_"
MAX_BYTES = 10 * 1024 * 1024
MAX_STUDY_CHARS = 12000
TOOLS = {
    "summary": "Write a short summary as bullet points.",
    "mcqs": "Write 5 multiple choice questions with options A to D as a list. Put an answer key at the end.",
    "flashcards": "Write 8 flashcards as a numbered list, each with Q and A on separate lines.",
}

app = FastAPI(title="Safha AI API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
database = chromadb.PersistentClient(path=str(DB_PATH))


class ChatRequest(BaseModel):
    """A question about one uploaded document."""

    document_id: str
    question: str = Field(min_length=1, max_length=1000)


def read_pages(filename, data):
    """Return the text of a file as numbered pages (sections for DOCX and TXT)."""
    if filename.lower().endswith(".pdf"):
        return load_pdf(io.BytesIO(data))
    try:
        if filename.lower().endswith(".docx"):
            document = Document(io.BytesIO(data))
            lines = [p.text for p in document.paragraphs]
            lines += [c.text for t in document.tables for r in t.rows for c in r.cells]
            text = "\n".join(lines)
        else:
            text = data.decode("utf-8-sig", errors="replace")
    except Exception as error:
        print(f"Error while reading file: {error}")
        return []
    text = " ".join(text.split())
    return [
        {"page": number, "text": text[start : start + 1500]}
        for number, start in enumerate(range(0, len(text), 1500), start=1)
    ]


def get_session(x_session_id: str = Header(min_length=16, max_length=64)):
    """Return the random ID that the browser sends to identify itself."""
    return x_session_id


def get_collection(document_id, session):
    """Return a document of this session or raise 404."""
    try:
        collection = database.get_collection(PREFIX + document_id)
    except Exception as error:
        print(f"Document lookup failed: {error}")
        raise HTTPException(404, "Document not found.")
    if collection.metadata.get("owner") != session:
        raise HTTPException(404, "Document not found.")
    return collection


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
def list_documents(session: str = Depends(get_session)):
    """List the documents of this session."""
    names = [getattr(item, "name", item) for item in database.list_collections()]
    collections = [database.get_collection(n) for n in names if n.startswith(PREFIX)]
    return [describe(c) for c in collections if c.metadata.get("owner") == session]


@app.post("/documents", status_code=201)
def upload_document(file: UploadFile = File(...), session: str = Depends(get_session)):
    """Index an uploaded PDF, DOCX or TXT file in its own collection."""
    if not file.filename.lower().endswith((".pdf", ".docx", ".txt")):
        raise HTTPException(400, "Only PDF, DOCX and TXT files are supported.")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 10 MB.")

    print(f"Indexing {file.filename}...")
    chunks = process_pages(read_pages(file.filename, data))
    if not chunks:
        raise HTTPException(422, "No text found. The file may be empty, scanned or broken.")

    collection = database.create_collection(
        PREFIX + uuid.uuid4().hex,
        metadata={"hnsw:space": "cosine", "name": file.filename, "size": len(data), "owner": session},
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
def delete_document(document_id: str, session: str = Depends(get_session)):
    """Delete a document and its chunks."""
    database.delete_collection(get_collection(document_id, session).name)
    return {"deleted": document_id}


@app.post("/chat")
def chat(request: ChatRequest, session: str = Depends(get_session)):
    """Answer a question and return the source chunks."""
    collection = get_collection(request.document_id, session)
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


class StudyRequest(BaseModel):
    """A study tool to run on one document."""

    document_id: str
    tool: str


@app.post("/study")
def study(request: StudyRequest, session: str = Depends(get_session)):
    """Create a summary, MCQs or flashcards from a document."""
    if request.tool not in TOOLS:
        raise HTTPException(400, "Unknown study tool.")
    collection = get_collection(request.document_id, session)
    client = load_client()
    if client is None:
        raise HTTPException(500, "GROQ_API_KEY is missing.")

    data = collection.get()
    rows = sorted(
        zip(data["ids"], data["metadatas"], data["documents"]),
        key=lambda row: int(row[0]),
    )
    sources, used = [], 0
    for _, meta, text in rows:
        if used + len(text) > MAX_STUDY_CHARS:
            break
        sources.append({"page": meta["page"], "text": text})
        used += len(text)
    context = "\n\n".join(f"[page {s['page']}] {s['text']}" for s in sources)
    prompt = (
        "You are a study assistant. Use ONLY the notes given. "
        "Cite pages like (page 2). Do not use tables. Answer in English."
    )
    try:
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0.3,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"{TOOLS[request.tool]}\n\nNotes:\n{context}"},
            ],
        )
    except Exception as error:
        print(f"Model call failed: {error}")
        raise HTTPException(502, "The AI model did not respond. Try again.")
    answer = response.choices[0].message.content
    if len(sources) < len(rows):
        last = sources[-1]["page"] if sources else 0
        answer += f"\n\n*Note: this document is long, so only the text up to page {last} was used.*"
    return {"answer": answer, "sources": sources}
