<p align="center"><img src="assets/safha_logo.png" alt="Safha AI" width="380"></p>

# Safha AI

**Every answer, with its page.** Upload your study notes, ask questions and get answers with citations. "Safha" means "page" in Urdu.

![Chat with page citations](assets/Screenshot3.png)

| Welcome screen | Summary |
|---|---|
| ![Welcome screen](assets/Screenshot2.png) | ![Summary](assets/Screenshot5.png) |
| **MCQs** | **Flashcards** |
| ![MCQs](assets/Screenshot6.png) | ![Flashcards](assets/Screenshot4.png) |

**Live demo:** [safha-ai.streamlit.app](https://safha-ai.streamlit.app)

The live demo is a lighter Streamlit version (PDF only). The full Next.js and FastAPI version runs locally.

## Overview

Safha AI is a full stack Retrieval Augmented Generation (RAG) application that helps students study from their own material. Each answer is grounded in the uploaded document and linked to its source, so it can be verified.

## Features

* PDF, DOCX and TXT upload with a separate index for each document
* Document search, summaries, MCQs and flashcards
* Answers based only on your notes, with a "not found" reply otherwise
* Clickable citations that open the source text
* Chat history saved in your browser, copy and regenerate buttons

## How it works

1. The document text is split into overlapping chunks that keep their page or section numbers.
2. Chunks are embedded with all MiniLM L6 v2 and stored in ChromaDB.
3. The closest chunks for a question are sent to `openai/gpt-oss-20b` on Groq.
4. The answer is shown with the pages it cites.

## Architecture

```
Next.js UI  →  FastAPI  →  ChromaDB (retrieval)  →  Groq LLM  →  cited answer
```

| Layer | Technology |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind CSS, Framer Motion |
| Backend | FastAPI, Python |
| Retrieval | ChromaDB, all MiniLM L6 v2 embeddings |
| Generation | `openai/gpt-oss-20b` on Groq |

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Server status |
| GET | `/documents` | List documents |
| POST | `/documents` | Upload and index a PDF, DOCX or TXT file |
| DELETE | `/documents/{id}` | Delete a document |
| POST | `/chat` | Ask a question, get an answer with sources |
| POST | `/study` | Create a summary, MCQs or flashcards |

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

* Scanned PDFs are not supported
* DOCX and TXT cite sections instead of pages
* No user accounts, so it is meant for local use

## Roadmap

* Revision notes and concept explanations
* Deployment with separate data for each user

## About the author

**Muzammil Zulfiqar**

BS Artificial Intelligence student at the University of Science and Technology Bannu, Pakistan. Microsoft Student Ambassador. Completed a Machine Learning Engineer Internship at FlyRank.ai (remote, July to September 2026).

| Profile | Link |
|---|---|
| Portfolio | [muzammilzulfiqar.vercel.app](https://muzammilzulfiqar.vercel.app) |
| GitHub | [muzammil-12345](https://github.com/muzammil-12345) |
| LinkedIn | [Muzammil Zulfiqar](https://linkedin.com/in/muzammil-zulfiqar-895660375) |
| Email | muzammilzulfi01@gmail.com |

Feedback and suggestions are welcome. If you find this project useful, please consider giving it a star.
