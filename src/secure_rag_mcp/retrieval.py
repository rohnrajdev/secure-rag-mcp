# src/secure_rag_mcp/retrieval.py
from pathlib import Path

from secure_rag_mcp.auth import allowed_teams
from secure_rag_mcp.chunking import parse_frontmatter

DOCS_DIR = (Path(__file__).resolve().parent / "data").resolve()
ALLOWED_EXTENSIONS = {".txt", ".md"}
EXCLUDED_FILES = {"test_questions_all.md"}


def _not_found(name: str) -> ValueError:
    return ValueError(f"File not found or type not allowed: {name}")


def list_files(team: str | None = None) -> list[str]:
    names = sorted(
        str(p.relative_to(DOCS_DIR))
        for p in DOCS_DIR.rglob("*")
        if p.is_file() and p.suffix in ALLOWED_EXTENSIONS and p.name not in EXCLUDED_FILES
    )
    if team is None:
        return names
    return [name for name in names if _document_team(name) in allowed_teams(team)]


def read_file(name: str, team: str | None = None) -> str:
    path = (DOCS_DIR / name).resolve()
    # Security: block path traversal like "../../.env"
    if not path.is_relative_to(DOCS_DIR):
        raise ValueError("Access outside the documents folder is not allowed")
    if path.name in EXCLUDED_FILES or path.suffix not in ALLOWED_EXTENSIONS or not path.is_file():
        raise _not_found(name)
    text = path.read_text(encoding="utf-8")
    if team is not None and _document_team(name) not in allowed_teams(team):
        raise _not_found(name)
    return text


def _document_team(name: str) -> str:
    """Team from the document header, not the filename."""
    path = (DOCS_DIR / name).resolve()
    if not path.is_file():
        return ""
    header, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
    return header.get("team", "")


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