import os

from dotenv import load_dotenv
from groq import Groq

from search import BASE_DIR, CHUNKS_PATH, load_chunks, save_to_database

MODEL = "openai/gpt-oss-20b"
TOP_K = 4
NOT_FOUND = "This was not found in the notes."

SYSTEM_PROMPT = f"""You are a study assistant.
Answer ONLY from the notes given by the user. Do not use outside knowledge.
Keep the answer short and cite pages like (page 2).
If the notes do not contain the answer, reply exactly: {NOT_FOUND}"""


def load_client():
    """Read the API key from .env and create the Groq client."""
    load_dotenv(BASE_DIR / ".env", encoding="utf-8-sig")
    key = os.getenv("GROQ_API_KEY")
    if not key:
        print("GROQ_API_KEY is missing in the .env file.")
        return None
    return Groq(api_key=key)


def answer_question(client, collection, question):
    """Retrieve the closest chunks and ask the model to answer from them."""
    results = collection.query(
        query_texts=[question], n_results=min(TOP_K, collection.count())
    )
    context = "\n\n".join(
        f"[page {meta['page']}] {text}"
        for text, meta in zip(results["documents"][0], results["metadatas"][0])
    )
    try:
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Notes:\n{context}\n\nQuestion: {question}"},
            ],
        )
    except Exception as error:
        print(f"Error while calling the model: {error}")
        return
    print(f"\n{response.choices[0].message.content}")


def main():
    """Build the database and answer questions."""
    client = load_client()
    chunks = load_chunks(CHUNKS_PATH)
    if client is None or not chunks:
        return
    collection = save_to_database(chunks)
    while True:
        question = input("\nAsk a question (or type exit): ").strip()
        if question.lower() == "exit":
            break
        if question:
            answer_question(client, collection, question)


if __name__ == "__main__":
    main()