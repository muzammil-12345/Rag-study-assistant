import json
from pathlib import Path

from pypdf import PdfReader

BASE_DIR = Path(__file__).resolve().parent.parent
PDF_PATH = BASE_DIR / "data" / "raw" / "notes.pdf"
OUTPUT_PATH = BASE_DIR / "data" / "processed" / "chunks.json"
CHUNK_SIZE = 300
OVERLAP = 60


def load_pdf(path):
    """Read a PDF and return a list of pages with their text."""
    print(f"Loading {path}...")
    try:
        reader = PdfReader(path)
        pages = [
            {"page": number, "text": page.extract_text() or ""}
            for number, page in enumerate(reader.pages, start=1)
        ]
    except Exception as error:
        print(f"Error while reading PDF: {error}")
        return []
    print(f"Loaded {len(pages)} pages.")
    return pages


def process_pages(pages):
    """Split each page into overlapping chunks, keeping the page number."""
    print("Creating chunks...")
    chunks = []
    step = CHUNK_SIZE - OVERLAP
    for page in pages:
        text = " ".join(page["text"].split())
        for start in range(0, len(text), step):
            chunks.append({
                "id": len(chunks),
                "page": page["page"],
                "text": text[start:start + CHUNK_SIZE],
            })
            if start + CHUNK_SIZE >= len(text):
                break
    print(f"Created {len(chunks)} chunks.")
    return chunks


def save_chunks(chunks, path):
    """Save chunks to a JSON file."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as file:
            json.dump(chunks, file, ensure_ascii=False, indent=2)
        print(f"Saved to {path}")
    except OSError as error:
        print(f"Error while saving: {error}")


def main():
    """Run the load, process and save steps."""
    pages = load_pdf(PDF_PATH)
    chunks = process_pages(pages)
    if not chunks:
        print("No text found. Check the PDF.")
        return
    save_chunks(chunks, OUTPUT_PATH)


if __name__ == "__main__":
    main()