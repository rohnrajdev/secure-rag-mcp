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


def chunk_document(name: str, text: str, file_hash: str) -> list[Document]:
    """Split one file into chunks, each tagged with metadata."""
    if name.endswith(".md"):
        sections = _markdown.split_text(text)   # split by headings first
        chunks = _recursive.split_documents(sections)  # then by size
    else:
        chunks = _recursive.split_documents([Document(page_content=text)])

    chunks = [c for c in chunks if c.page_content.strip()]
    for i, chunk in enumerate(chunks):
        chunk.metadata.update(
            {
                "file": name,
                "chunk": i,
                "total_chunks": len(chunks),
                "hash": file_hash,
            }
        )
    return chunks