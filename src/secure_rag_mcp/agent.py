import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_ollama import ChatOllama

from secure_rag_mcp import vectorstore

load_dotenv(Path(__file__).resolve().parent / ".env")


def _chat() -> ChatOllama:
    return ChatOllama(
        model=os.environ.get("OLLAMA_MODEL", "llama3.1:latest"),
        base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
    )


def _message_text(message) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict):
            parts.append(block.get("text", ""))
    return "".join(parts)


def answer_question(query: str, top_k: int = 3, team: str | None = None) -> dict:
    """Answer from retrieved chunks and return those chunks as citations."""
    hits = vectorstore.search(query, top_k=top_k, team=team)
    citations = [
        {
            "n": i,
            "file": hit["file"],
            "chunk": hit["chunk"],
            "section": hit["section"],
            "text": hit["text"],
        }
        for i, hit in enumerate(hits, start=1)
    ]
    if not citations:
        return {"answer": "No matching documents.", "citations": []}

    context = "\n\n".join(
        f"[{c['n']}] {c['file']}"
        + (f" — {c['section']}" if c["section"] else "")
        + f"\n{c['text']}"
        for c in citations
    )
    prompt = (
        "Answer the question using only the sources below. "
        "Cite sources as [1], [2]. "
        "If the sources do not contain the answer, say you do not know.\n\n"
        f"Sources:\n{context}\n\nQuestion: {query}"
    )
    reply = _chat().invoke(prompt)
    return {"answer": _message_text(reply), "citations": citations}
