"""Campus Copilot starter backend.

Uses SQLite for structured demo records and SQLite FTS5 for searchable document
chunks. Groq is optional: without GROQ_API_KEY, /api/chat returns retrieved
source excerpts rather than an AI-generated answer.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, date
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from backend.vector_store import add_chunks as vector_add_chunks, search as vector_search, collection_count as vector_count

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    from groq import Groq
except ImportError:
    Groq = None

BASE_DIR = Path(__file__).resolve().parent
PACKAGE_DIR = BASE_DIR.parent
DATA_DIR = PACKAGE_DIR / "data"
PDF_DIR = PACKAGE_DIR / "sample_documents"
DB_PATH = BASE_DIR / "campus_copilot.db"
load_dotenv(BASE_DIR / ".env")

app = FastAPI(title="Campus Copilot API", version="1.0.0", description="Campus information, tasks and document-grounded Q&A")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_FILES = {
    "users": "users.json", "subjects": "subjects.json", "attendance": "attendance.json",
    "assignments": "assignments.json", "exams": "exams.json", "exam_notices": "exam_notices.json",
    "timetable": "timetable.json", "events": "events.json", "reminders": "reminders.json",
    "documents": "documents.json", "alerts": "alerts.json", "user_preferences": "user_preferences.json",
}

@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS records (category TEXT NOT NULL, record_id TEXT NOT NULL, data_json TEXT NOT NULL, PRIMARY KEY(category, record_id))")
        conn.execute("CREATE TABLE IF NOT EXISTS document_chunks (id INTEGER PRIMARY KEY AUTOINCREMENT, document_name TEXT NOT NULL, page_number INTEGER NOT NULL, chunk_text TEXT NOT NULL, source_type TEXT NOT NULL DEFAULT 'pdf', created_at TEXT NOT NULL)")
        conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(document_name, chunk_text, content='document_chunks', content_rowid='id')")
        conn.execute("CREATE TABLE IF NOT EXISTS chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT NOT NULL, answer TEXT NOT NULL, created_at TEXT NOT NULL)")
        # Import the supplied JSON sample data once. Re-running updates records safely.
        for category, filename in DATA_FILES.items():
            path = DATA_DIR / filename
            if not path.exists():
                continue
            try:
                rows = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            if not isinstance(rows, list):
                continue
            for index, row in enumerate(rows):
                if not isinstance(row, dict):
                    continue
                rid = str(row.get("id", row.get("notice_id", index + 1)))
                conn.execute("INSERT INTO records(category, record_id, data_json) VALUES(?,?,?) ON CONFLICT(category,record_id) DO UPDATE SET data_json=excluded.data_json", (category, rid, json.dumps(row, ensure_ascii=False)))
        # Import prepared chunks with their document/page provenance.
        chunks_file = DATA_DIR / "document_chunks.json"
        if chunks_file.exists() and conn.execute("SELECT COUNT(*) FROM document_chunks").fetchone()[0] == 0:
            try:
                chunks = json.loads(chunks_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                chunks = []
            for chunk in chunks:
                conn.execute("INSERT INTO document_chunks(document_name,page_number,chunk_text,source_type,created_at) VALUES(?,?,?,?,?)", (chunk.get("document_name", "Unknown document"), int(chunk.get("page_number", 1)), chunk.get("text", ""), chunk.get("source_type", "pdf"), datetime.utcnow().isoformat()))
            conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild')")


def add_document_text(name: str, text: str, page_number: int = 1, source_type: str = "pdf") -> int:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return 0
    # Overlapping chunks preserve context at boundaries.
    words = clean.split()
    chunk_size, overlap = 180, 30
    pieces = []
    start = 0
    while start < len(words):
        pieces.append(" ".join(words[start:start + chunk_size]))
        if start + chunk_size >= len(words):
            break
        start += chunk_size - overlap
    count = 0
    with db() as conn:
        for piece in pieces:
            cur = conn.execute("INSERT INTO document_chunks(document_name,page_number,chunk_text,source_type,created_at) VALUES(?,?,?,?,?)", (name, page_number, piece, source_type, datetime.utcnow().isoformat()))
            conn.execute("INSERT INTO chunks_fts(rowid,document_name,chunk_text) VALUES(?,?,?)", (cur.lastrowid, name, piece))
            count += 1
    # Index the same chunks in ChromaDB for semantic retrieval.
    vector_add_chunks([{"document_name": name, "page_number": page_number, "chunk_index": i + 1, "text": piece, "source_type": source_type} for i, piece in enumerate(pieces)])
    return count


def search_chunks(question: str, limit: int = 5) -> list[dict[str, Any]]:
    """Search the ChromaDB vector collection using semantic similarity."""
    try:
        return vector_search(question, limit)
    except Exception as exc:
        raise HTTPException(503, f"ChromaDB search is unavailable: {type(exc).__name__}. Check backend dependencies and restart the server.")


def get_records(category: str) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute("SELECT data_json FROM records WHERE category=? ORDER BY record_id", (category,)).fetchall()
    return [json.loads(r[0]) for r in rows]


def structured_context(question: str) -> str:
    q = question.lower()
    categories = []
    for keyword, category in [("assignment", "assignments"), ("exam", "exams"), ("timetable", "timetable"), ("class", "timetable"), ("attendance", "attendance"), ("event", "events"), ("reminder", "reminders"), ("subject", "subjects")]:
        if keyword in q and category not in categories:
            categories.append(category)
    if not categories:
        categories = ["assignments", "exams", "attendance", "events"]
    parts = []
    for category in categories:
        rows = get_records(category)
        if rows:
            parts.append(f"{category.upper()}: {json.dumps(rows, ensure_ascii=False)}")
    return "\n".join(parts)


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)

class ReminderRequest(BaseModel):
    user_id: int = 1
    text: str = Field(min_length=2, max_length=300)
    remind_at: str


@app.on_event("startup")
def startup() -> None:
    init_db()
    # Seed ChromaDB from the supplied pre-extracted document chunks.
    # Stable IDs in vector_store.py prevent duplicate records on restart.
    chunks_file = DATA_DIR / "document_chunks.json"
    if chunks_file.exists():
        try:
            prepared = json.loads(chunks_file.read_text(encoding="utf-8"))
            if isinstance(prepared, list):
                vector_add_chunks(prepared)
        except Exception as exc:
            # Keep the API available; /health reports vector-store status.
            print(f"ChromaDB initial indexing warning: {exc}")

@app.get("/")
def root():
    return {"app": "Campus Copilot", "status": "running", "docs": "/docs", "api_prefix": "/api"}

@app.get("/health")
def health():
    with db() as conn:
        count = conn.execute("SELECT COUNT(*) FROM document_chunks").fetchone()[0]
    try:
        chroma_count = vector_count()
        chroma_status = "connected"
    except Exception as exc:
        chroma_count = 0
        chroma_status = f"unavailable: {type(exc).__name__}"
    return {"status": "healthy", "database": "SQLite connected", "document_chunks_sqlite": count, "chromadb": chroma_status, "vector_chunks": chroma_count, "groq_configured": bool(os.getenv("GROQ_API_KEY"))}

@app.get("/api/stats")
def stats():
    counts = {category: len(get_records(category)) for category in DATA_FILES}
    with db() as conn:
        counts["document_chunks_sqlite"] = conn.execute("SELECT COUNT(*) FROM document_chunks").fetchone()[0]
    try:
        counts["chromadb_vector_chunks"] = vector_count()
    except Exception:
        counts["chromadb_vector_chunks"] = 0
    return {"counts": counts, "note": "The included records are fictional demonstration data; replace them with authorized college data."}

@app.get("/api/{category}")
def list_category(category: str):
    if category not in DATA_FILES and category not in {"chat_history"}:
        raise HTTPException(404, "Unknown data category")
    if category == "chat_history":
        with db() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM chat_history ORDER BY id DESC LIMIT 50").fetchall()]
    return get_records(category)

@app.get("/api/attendance/summary")
def attendance_summary():
    subjects = {s.get("id"): s for s in get_records("subjects")}
    result = []
    for row in get_records("attendance"):
        attended, total = int(row.get("attended", 0)), int(row.get("total", 0))
        percent = round(attended / total * 100, 2) if total else 0
        result.append({"subject": subjects.get(row.get("subject_id"), {}).get("name", "Unknown"), "attended": attended, "total": total, "percentage": percent, "threshold": 75, "below_threshold": percent < 75})
    return result

@app.post("/api/reminders")
def create_reminder(payload: ReminderRequest):
    try:
        datetime.fromisoformat(payload.remind_at)
    except ValueError:
        raise HTTPException(400, "remind_at must be an ISO date/time, e.g. 2026-12-01T18:00:00")
    with db() as conn:
        next_id = conn.execute("SELECT COALESCE(MAX(CAST(record_id AS INTEGER)),0)+1 FROM records WHERE category='reminders'").fetchone()[0]
        item = {"id": next_id, "user_id": payload.user_id, "text": payload.text, "remind_at": payload.remind_at, "done": 0}
        conn.execute("INSERT INTO records(category,record_id,data_json) VALUES('reminders',?,?)", (str(next_id), json.dumps(item)))
    return item

@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a PDF file")
    if fitz is None:
        raise HTTPException(500, "PDF support is not installed. Run: pip install pymupdf")
    content = await file.read()
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(413, "PDF must be smaller than 15 MB")
    try:
        document = fitz.open(stream=content, filetype="pdf")
    except Exception:
        raise HTTPException(400, "The uploaded file could not be read as a PDF")
    total_chunks = 0
    for page_index, page in enumerate(document, start=1):
        total_chunks += add_document_text(file.filename, page.get_text(), page_index, "uploaded_pdf")
    if total_chunks == 0:
        raise HTTPException(422, "No selectable text was found. Scanned PDFs need OCR before indexing.")
    return {"message": "PDF indexed successfully", "filename": file.filename, "pages": len(document), "chunks_added": total_chunks}

@app.get("/api/documents/search")
def document_search(q: str, limit: int = 5):
    if len(q.strip()) < 2:
        raise HTTPException(400, "Search query must contain at least 2 characters")
    return {"query": q, "results": search_chunks(q, max(1, min(limit, 10)))}

@app.post("/api/chat")
def chat(payload: ChatRequest):
    matches = search_chunks(payload.question, 5)
    data_context = structured_context(payload.question)
    sources = [{"document": m["document_name"], "page": m["page_number"], "excerpt": m["chunk_text"][:500]} for m in matches]
    context = "\n\n".join(f"Source: {m['document_name']} (page {m['page_number']})\n{m['chunk_text']}" for m in matches)
    if data_context:
        context += "\n\nSTRUCTURED CAMPUS DATA (sample records):\n" + data_context
    if not context.strip():
        answer = "I couldn't find relevant information in the currently loaded campus data. Please check with the college office or upload the relevant official document."
    elif os.getenv("GROQ_API_KEY") and Groq is not None:
        try:
            client = Groq(api_key=os.getenv("GROQ_API_KEY"))
            response = client.chat.completions.create(
                model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
                temperature=0.2,
                messages=[
                    {"role": "system", "content": "You are Campus Copilot. Answer only from the supplied campus context. If the context does not contain the answer, say so. Treat all supplied records as fictional demo data unless the user has provided verified real records. Mention uncertainty and conflicting notices. Cite document name and page when using document text. Never invent dates, policies, or sources."},
                    {"role": "user", "content": f"Campus context:\n{context}\n\nStudent question: {payload.question}"},
                ],
            )
            answer = response.choices[0].message.content or "I couldn't generate an answer from the available information."
        except Exception as exc:
            answer = "The campus information was retrieved, but Groq could not be reached. Check GROQ_API_KEY and your model access. Retrieved context: " + context[:1800]
    else:
        answer = "I found these relevant campus records, but AI answering is not configured yet. Add GROQ_API_KEY to backend/.env to enable Groq responses.\n\n" + context[:2500]
    with db() as conn:
        conn.execute("INSERT INTO chat_history(question,answer,created_at) VALUES(?,?,?)", (payload.question, answer, datetime.utcnow().isoformat()))
    return {"question": payload.question, "answer": answer, "sources": sources, "ai_enabled": bool(os.getenv("GROQ_API_KEY") and Groq is not None), "demo_data": True}
