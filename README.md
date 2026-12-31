<p align="center"><img src="assets/safha_logo.png" alt="Safha AI" width="380"></p>

# Safha AI

**Every answer, with its page.** Upload your study notes as a PDF, ask questions and get answers with page citations. "Safha" means "page" in Urdu.

![Safha AI screenshot](assets/screenshot.png)

## Features

* PDF upload with a separate index for each document
* Answers based only on your notes, with a "not found" reply otherwise
* Clickable page citations that open the source text
* Chat history saved in your browser, copy and regenerate buttons

## How it works

1. The PDF text is split into overlapping chunks that keep their page numbers.
2. Chunks are embedded with all MiniLM L6 v2 and stored in ChromaDB.
3. The closest chunks for a question are sent to `openai/gpt-oss-20b` on Groq.
4. The answer is shown with the pages it cites.

## Tech stack

Next.js, TypeScript, Tailwind CSS, FastAPI, ChromaDB, Groq

## Run locally (Windows)

You need Python, Node.js and a free [Groq API key](https://console.groq.com).

```powershell
git clone https://github.com/muzammil-12345/Rag-study-assistant.git
cd Rag-study-assistant
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
"GROQ_API_KEY=your_key" | Out-File -Encoding utf8 .env
uvicorn main:app --app-dir backend --reload
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. API docs are at http://localhost:8000/docs.

## Current limitations

* PDF only, and scanned PDFs are not supported
* No user accounts, so it is meant for local use

## Roadmap

* DOCX and TXT upload
* MCQs, summaries and flashcards
* Deployment with separate data for each user

## Author

[Muzammil Zulfiqar](https://muzammilzulfiqar.vercel.app), BS Artificial Intelligence student
