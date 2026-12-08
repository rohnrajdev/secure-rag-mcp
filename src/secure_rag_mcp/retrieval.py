# src/secure_rag_mcp/retrieval.py
from pathlib import Path

DOCS_DIR = (Path(__file__).resolve().parent / "data").resolve()
ALLOWED_EXTENSIONS = {".txt", ".md"}


def list_files() -> list[str]:
    return sorted(
        str(p.relative_to(DOCS_DIR))
        for p in DOCS_DIR.rglob("*")
        if p.is_file() and p.suffix in ALLOWED_EXTENSIONS
    )


def read_file(name: str) -> str:
    path = (DOCS_DIR / name).resolve()
    # Security: block path traversal like "../../.env"
    if not path.is_relative_to(DOCS_DIR):
        raise ValueError("Access outside the documents folder is not allowed")
    if path.suffix not in ALLOWED_EXTENSIONS or not path.is_file():
        raise ValueError(f"File not found or type not allowed: {name}")
    return path.read_text(encoding="utf-8")


def chunk_text(text: str, size: int = 800, overlap: int = 100) -> list[str]:
    step = size - overlap
    return [text[i : i + size] for i in range(0, len(text), step)]


def search(query: str, top_k: int = 3) -> list[dict]:
    terms = [t for t in query.lower().split() if len(t) > 2]
    results = []
    for name in list_files():
        for i, chunk in enumerate(chunk_text(read_file(name))):
            score = sum(chunk.lower().count(t) for t in terms)
            if score > 0:
                results.append({"file": name, "chunk": i, "score": score, "text": chunk})
    results.sort(key=lambda r: r["score"], reverse=True)
    return results[:top_k]