# src/secure_rag_mcp/chunking.py
from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

CHUNK_SIZE = 800
CHUNK_OVERLAP = 100

_recursive = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
)
_markdown = MarkdownHeaderTextSplitter(
    headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
    strip_headers=False,
)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Split a leading `--- key: value ---` header from the document body."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    header = {}
    for line in text[3:end].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        header[key.strip()] = value.strip()
    body = text[end + 4 :].lstrip("\n")
    return header, body


def chunk_document(name: str, text: str, file_hash: str) -> list[Document]:
    """Split one file into chunks, each tagged with metadata."""
    header, body = parse_frontmatter(text)
    source = body if body.strip() else text
    if name.endswith(".md"):
        sections = _markdown.split_text(source)  # split by headings first
        chunks = _recursive.split_documents(sections)  # then by size
    else:
        chunks = _recursive.split_documents([Document(page_content=source)])

    chunks = [c for c in chunks if c.page_content.strip()]
    for i, chunk in enumerate(chunks):
        chunk.metadata.update(
            {
                "file": name,
                "chunk": i,
                "total_chunks": len(chunks),
                "hash": file_hash,
                "team": header.get("team", ""),
                "date": header.get("date", ""),
                "version": header.get("version", ""),
                "doc_id": header.get("doc_id", ""),
            }
        )
    return chunks