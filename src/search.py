import json
from pathlib import Path

import chromadb

BASE_DIR = Path(__file__).resolve().parent.parent
CHUNKS_PATH = BASE_DIR / "data" / "processed" / "chunks.json"
DB_PATH = BASE_DIR / "data" / "chroma"
COLLECTION_NAME = "notes"
TOP_K = 2


def load_chunks(path):
    """Load chunks from the JSON file."""
    print(f"Loading {path}...")
    try:
        with open(path, "r", encoding="utf-8") as file:
            chunks = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        print(f"Error while loading chunks: {error}")
        return []
    print(f"Loaded {len(chunks)} chunks.")
    return chunks


def save_to_database(chunks):
    """Embed the chunks and store them in a fresh Chroma collection."""
    print("Creating embeddings (first run downloads a small model)...")
    client = chromadb.PersistentClient(path=str(DB_PATH))
    existing = [getattr(item, "name", item) for item in client.list_collections()]
    if COLLECTION_NAME in existing:
        client.delete_collection(COLLECTION_NAME)
    collection = client.create_collection(
        COLLECTION_NAME, metadata={"hnsw:space": "cosine"}
    )
    collection.add(
        ids=[str(chunk["id"]) for chunk in chunks],
        documents=[chunk["text"] for chunk in chunks],
        metadatas=[{"page": chunk["page"]} for chunk in chunks],
    )
    print(f"Stored {collection.count()} chunks.")
    return collection


def search(collection, question):
    """Print the chunks closest to the question."""
    results = collection.query(
        query_texts=[question], n_results=min(TOP_K, collection.count())
    )
    for text, meta, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        print(f"\nPage {meta['page']} (distance {distance:.3f})")
        print(text[:250])


def main():
    """Load chunks, build the database and answer test searches."""
    chunks = load_chunks(CHUNKS_PATH)
    if not chunks:
        print("Run ingest.py first.")
        return
    collection = save_to_database(chunks)
    while True:
        question = input("\nAsk a question (or type exit): ").strip()
        if question.lower() == "exit":
            break
        if question:
            search(collection, question)


if __name__ == "__main__":
    main()
