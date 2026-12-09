# src/secure_rag_mcp/vectorstore.py
import hashlib
import os
import re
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
            meta.get("hash") == file_hash
            and "chunk" in meta
            and "team" in meta
            and "doc_id" in meta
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


_STOPWORDS = frozenset(
    """
    how what when where who why which does did the and for with from into over
    after before about than then this that your you our their its are was were
    have has had not can may must should will would per within until much many
    long does into who whom whose
    """.split()
)


def _terms(query: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", query.lower())
    return [word for word in words if len(word) > 2 and word not in _STOPWORDS]


def _version_key(value: str | None) -> tuple[int, ...]:
    parts = []
    for piece in str(value or "0").split("."):
        digits = "".join(char for char in piece if char.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def _overlap(query: str, text: str, headings: str = "") -> int:
    """Score a chunk by distinctive query words, with extra weight on its headings."""
    terms = _terms(query)
    if not terms:
        return 0
    body = text.lower()
    heading = headings.lower()
    score = 0
    for term in terms:
        stem = term[:5]
        if term in heading or (len(term) >= 5 and stem in heading):
            score += 3
        elif term in body:
            score += 1
    return score


def _with_matching_neighbor(hits: list[dict], chosen: list[dict]) -> list[dict]:
    """Keep a same-file section next to the best hit when it also matches the query."""
    if not chosen:
        return chosen
    top = chosen[0]
    same = sorted(
        (
            hit
            for hit in hits
            if hit["file"] == top["file"] and hit.get("chunk") is not None
        ),
        key=lambda hit: hit["chunk"],
    )
    index = next((i for i, hit in enumerate(same) if hit["chunk"] == top.get("chunk")), None)
    if index is None:
        return chosen
    chosen = list(chosen)
    seen = {(hit["file"], hit.get("chunk")) for hit in chosen}
    neighbors = []
    if index > 0:
        neighbors.append(same[index - 1])
    if index + 1 < len(same):
        neighbors.append(same[index + 1])
    for neighbor in neighbors:
        if neighbor.get("_rank", 0) <= 0:
            continue
        key = (neighbor["file"], neighbor.get("chunk"))
        if key in seen:
            continue
        chosen.append(neighbor)
        seen.add(key)
    return chosen


def _drop_older_versions(hits: list[dict]) -> list[dict]:
    """Keep every section of the newest version when two files share a doc_id."""
    latest: dict[str, tuple[int, ...]] = {}
    for hit in hits:
        doc_id = hit.get("doc_id") or ""
        if not doc_id:
            continue
        key = _version_key(hit.get("version"))
        if doc_id not in latest or key > latest[doc_id]:
            latest[doc_id] = key
    return [
        hit
        for hit in hits
        if not hit.get("doc_id") or _version_key(hit.get("version")) == latest[hit["doc_id"]]
    ]


def search(query: str, top_k: int = 3, team: str | None = None) -> list[dict]:
    store = get_store()
    if not store.get(limit=1)["ids"]:
        index_documents()

    pool = max(top_k, 16)
    kwargs = {"k": pool}
    if team is not None:
        kwargs["filter"] = team_filter(team)
    results = store.similarity_search_with_score(query, **kwargs)
    allowed = allowed_teams(team) if team is not None else None
    hits = []
    for doc, score in results:
        if allowed is not None and doc.metadata.get("team") not in allowed:
            continue
        headings = " ".join(
            str(doc.metadata.get(name) or "") for name in ("h1", "h2", "h3")
        )
        hits.append(
            {
                "file": doc.metadata.get("file"),
                "chunk": _chunk_number(doc),
                "section": doc.metadata.get("h3") or doc.metadata.get("h2") or doc.metadata.get("h1"),
                "team": doc.metadata.get("team"),
                "date": doc.metadata.get("date"),
                "version": doc.metadata.get("version"),
                "doc_id": doc.metadata.get("doc_id"),
                "distance": round(score, 4),
                "text": doc.page_content,
                "_rank": _overlap(query, doc.page_content, headings),
            }
        )
    hits = _drop_older_versions(hits)
    hits.sort(key=lambda hit: (hit["_rank"], -hit["distance"]), reverse=True)
    chosen = _with_matching_neighbor(hits, hits[:top_k])
    for hit in chosen:
        hit.pop("_rank", None)
    return chosen