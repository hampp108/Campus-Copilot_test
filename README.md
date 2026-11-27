# Campus Copilot — FastAPI + SQLite + ChromaDB + Groq

This backend uses the supplied campus demo datasets and PDF-derived chunks. It includes:

- **SQLite** for structured records (assignments, exams, attendance, events, timetable, reminders, etc.).
- **ChromaDB** as a persistent vector database for semantic document retrieval.
- **Sentence Transformers** (`all-MiniLM-L6-v2`) to create local text embeddings. The model is downloaded on first run and cached locally; no paid embeddings API is required.
- **PyMuPDF** to extract text from uploaded PDFs.
- **Groq** for answer generation using retrieved campus context (optional until you configure a key).
- **FastAPI** endpoints and interactive API docs.

## Run on macOS

From the extracted project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example backend/.env
```

Edit `backend/.env` and set your Groq key:

```env
GROQ_API_KEY=your_actual_groq_secret_key
GROQ_MODEL=openai/gpt-oss-120b
```

Do not commit `backend/.env` or share the key. Then start the API from the project root:

```bash
uvicorn backend.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for interactive API documentation.

## What happens on first startup?

1. SQLite is created at `backend/campus_copilot.db` and the supplied JSON records are imported.
2. ChromaDB creates a persistent collection named `campus_documents` under `data/chroma_db/`.
3. Prepared text chunks from `data/document_chunks.json` are embedded with `all-MiniLM-L6-v2` and inserted into ChromaDB. Stable IDs make this safe to repeat on restart.
4. The first embedding-model download can take a few minutes and requires internet access. After it is cached, embeddings run locally.

## Main endpoints

- `GET /` — basic app status
- `GET /health` — SQLite, ChromaDB, vector count and Groq configuration status
- `GET /api/stats` — counts of structured data and vector chunks
- `GET /api/assignments`, `/api/exams`, `/api/events`, `/api/timetable`, etc. — structured data
- `GET /api/attendance/summary` — attendance percentages
- `GET /api/documents/search?q=attendance` — semantic search in ChromaDB with source filename/page
- `POST /api/documents/upload` — upload and index a selectable-text PDF (`file` form field)
- `POST /api/chat` — retrieve relevant vector chunks and structured campus data, then generate a grounded Groq answer if configured
- `POST /api/reminders` — add a reminder to SQLite

Example chat request:

```json
{"question":"What is the minimum attendance requirement?"}
```

## Test the API

1. Start the server.
2. Visit `http://127.0.0.1:8000/docs`.
3. Try `GET /health` and confirm `chromadb` is `connected` and `vector_chunks` is greater than zero.
4. Try `GET /api/documents/search` with `q=attendance policy`.
5. Try `POST /api/chat` with the example question.
6. Upload a PDF using `POST /api/documents/upload`.

## Important limitations

- The bundled sample records and PDFs are fictional demonstration data, not verified college information. Confirm real dates and policies against official college notices before relying on them.
- Scanned/image-only PDFs are not OCR-processed; the upload endpoint reports when no selectable text is found.
- This is a hackathon MVP, not production-ready authentication or deployment. Login, role permissions, multi-agent orchestration, calendar integration and production security still need implementation.
- The vector database is local to the machine. For teammates to share the same live data, deploy the backend with persistent storage or provide each teammate with the same source files and index them locally.
