# src/secure_rag_mcp/cli.py
import sys
from pathlib import Path

from dotenv import load_dotenv

from secure_rag_mcp import vectorstore
from secure_rag_mcp.agent import answer_question

load_dotenv(Path(__file__).resolve().parent / ".env")


def ingest():
    stats = vectorstore.index_documents()
    total = len(vectorstore.get_store().get()["ids"])
    print(f"Indexed:  {stats['indexed']}")
    print(f"Skipped:  {stats['skipped']}")
    print(f"Removed:  {stats['removed']}")
    print(f"Total chunks in store: {total}")


def query():
    if len(sys.argv) < 2:
        sys.exit('Usage: uv run secure-rag-query "your question"')
    result = answer_question(" ".join(sys.argv[1:]))
    print(result["answer"])
    for c in result["citations"]:
        section = f" section={c['section']}" if c["section"] else ""
        print(f"\n[{c['n']}] {c['file']} #{c['chunk']}{section}")
        print(c["text"][:300])