"""ChromaDB vector store for Campus Copilot document retrieval.

Uses a local Sentence Transformers model. The first run downloads
all-MiniLM-L6-v2 once; later runs use the local cached model.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
CHROMA_DIR = PROJECT_DIR / "data" / "chroma_db"
MODEL_NAME = "all-MiniLM-L6-v2"

_client = None
_collection = None


def get_collection():
    """Create or open the persistent Chroma collection."""
    global _client, _collection
    if _collection is None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        embedding_function = SentenceTransformerEmbeddingFunction(model_name=MODEL_NAME)
        _collection = _client.get_or_create_collection(
            name="campus_documents",
            embedding_function=embedding_function,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def stable_id(document_name: str, page_number: int, chunk_index: int, text: str) -> str:
    raw = f"{document_name}|{page_number}|{chunk_index}|{text}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def add_chunks(chunks: list[dict[str, Any]]) -> int:
    """Insert/update chunks. Stable IDs make repeated startup imports safe."""
    if not chunks:
        return 0
    collection = get_collection()
    ids, documents, metadatas = [], [], []
    for index, chunk in enumerate(chunks):
        text = str(chunk.get("text", chunk.get("chunk_text", ""))).strip()
        if not text:
            continue
        name = str(chunk.get("document_name", "Uploaded document"))
        page = int(chunk.get("page_number", 1) or 1)
        chunk_index = int(chunk.get("chunk_index", index + 1) or index + 1)
        ids.append(stable_id(name, page, chunk_index, text))
        documents.append(text)
        metadatas.append({
            "document_name": name,
            "page_number": page,
            "chunk_index": chunk_index,
            "source_type": str(chunk.get("source_type", "pdf")),
        })
    if ids:
        collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    return len(ids)


def search(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Semantic nearest-neighbour search with source metadata."""
    collection = get_collection()
    if collection.count() == 0:
        return []
    result = collection.query(
        query_texts=[query],
        n_results=min(max(limit, 1), collection.count()),
        include=["documents", "metadatas", "distances"],
    )
    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]
    matches = []
    for text, metadata, distance in zip(documents, metadatas, distances):
        metadata = metadata or {}
        matches.append({
            "document_name": metadata.get("document_name", "Unknown document"),
            "page_number": int(metadata.get("page_number", 1)),
            "chunk_text": text,
            "source_type": metadata.get("source_type", "pdf"),
            "distance": float(distance),
        })
    return matches


def collection_count() -> int:
    return int(get_collection().count())
