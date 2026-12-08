# src/secure_rag_mcp/vectorstore.py
import hashlib
import os
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from secure_rag_mcp.retrieval import DOCS_DIR, list_files, read_file

from secure_rag_mcp.auth import allowed_teams, team_filter
from secure_rag_mcp.chunking import chunk_document

STORE_DIR = Path(
    os.environ.get("RAG_STORE_DIR", DOCS_DIR.parent / "vector_store")
).resolve()

splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
_store = None


def get_store() -> Chroma:
    global _store
    if _store is None:
        _store = Chroma(
            collection_name="documents",
            embedding_function=OllamaEmbeddings(
                model=os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text"),
                base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
            ),
            persist_directory=str(STORE_DIR),
        )
    return _store


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def index_documents() -> dict:
    """Embed new/changed files, drop deleted ones, skip unchanged ones."""
    store = get_store()
    current = set(list_files())
    stats = {"indexed": [], "skipped": [], "removed": []}

    # Remove chunks of files that no longer exist
    stored = store.get(include=["metadatas"])
    for id_, meta in zip(stored["ids"], stored["metadatas"]):
        if meta["file"] not in current:
            store.delete(ids=[id_])
            if meta["file"] not in stats["removed"]:
                stats["removed"].append(meta["file"])

    for name in sorted(current):
        text = read_file(name)
        file_hash = _hash(text)

        existing = store.get(where={"file": name}, include=["metadatas"])
        metas = existing["metadatas"] or []
        # Rebuild indexes that predate chunk or team metadata.
        if metas and all(
            meta.get("hash") == file_hash and "chunk" in meta and "team" in meta
            for meta in metas
        ):
            stats["skipped"].append(name)
            continue
        if existing["ids"]:
            store.delete(ids=existing["ids"])  # drop stale chunks

        # chunks = splitter.split_documents(
        #     [Document(page_content=text, metadata={"file": name, "hash": file_hash})]
        # )
        chunks = chunk_document(name, text, file_hash)
        if not chunks:
            continue
        store.add_documents(chunks, ids=[f"{name}::{i}" for i in range(len(chunks))])
        stats["indexed"].append(name)

    return stats


def _chunk_number(doc: Document) -> int | None:
    """Chunk index from metadata, or from an id like 'file.md::2'."""
    if "chunk" in doc.metadata:
        return doc.metadata["chunk"]
    suffix = (doc.id or "").rsplit("::", 1)[-1]
    if suffix.isdigit():
        return int(suffix)
    return None


def _overlap(query: str, text: str) -> int:
    terms = [term for term in query.lower().split() if len(term) > 2]
    lowered = text.lower()
    return sum(lowered.count(term) for term in terms)


def search(query: str, top_k: int = 3, team: str | None = None) -> list[dict]:
    store = get_store()
    if not store.get(limit=1)["ids"]:
        index_documents()

    pool = max(top_k, 12)
    kwargs = {"k": pool}
    if team is not None:
        kwargs["filter"] = team_filter(team)
    results = store.similarity_search_with_score(query, **kwargs)
    allowed = allowed_teams(team) if team is not None else None
    hits = [
        {
            "file": doc.metadata.get("file"),
            "chunk": _chunk_number(doc),
            "section": doc.metadata.get("h2") or doc.metadata.get("h1"),
            "team": doc.metadata.get("team"),
            "date": doc.metadata.get("date"),
            "version": doc.metadata.get("version"),
            "distance": round(score, 4),
            "text": doc.page_content,
        }
        for doc, score in results
        if allowed is None or doc.metadata.get("team") in allowed
    ]
    hits.sort(key=lambda hit: (_overlap(query, hit["text"]), -hit["distance"]), reverse=True)
    return hits[:top_k]