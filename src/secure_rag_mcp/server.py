import os
from pathlib import Path

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from secure_rag_mcp import retrieval, vectorstore
from secure_rag_mcp.agent import answer_question
from secure_rag_mcp.audit import audit
from secure_rag_mcp.auth import team_for_key

load_dotenv(Path(__file__).resolve().parent / ".env")

mcp = FastMCP("my-server")


def _caller_team() -> str:
    """Team comes from RAG_API_KEY, never from the tool arguments."""
    team = team_for_key(os.environ.get("RAG_API_KEY", "").strip())
    if team is None:
        raise ValueError("Unauthorized")
    return team


def _team_or_log(tool: str, query: str) -> str:
    try:
        return _caller_team()
    except ValueError:
        audit(tool, "unknown", query, "unauthorized")
        raise


@mcp.tool()
def list_documents() -> list[str]:
    """List documents the caller's team is allowed to see."""
    team = _team_or_log("list_documents", "")
    names = retrieval.list_files(team=team)
    audit("list_documents", team, "", "listed")
    return names


@mcp.tool()
def search_documents(query: str, top_k: int = 3) -> list[dict]:
    """Semantic search over documents the caller's team is allowed to see."""
    team = _team_or_log("search_documents", query)
    hits = vectorstore.search(query, top_k, team=team)
    audit("search_documents", team, query, "found" if hits else "not_found")
    return hits


@mcp.tool()
def ask_documents(query: str, top_k: int = 3) -> dict:
    """Answer a question from documents the caller's team is allowed to see."""
    team = _team_or_log("ask_documents", query)
    result = answer_question(query, top_k=top_k, team=team)
    outcome = "not_found" if not result["citations"] else "answered"
    audit("ask_documents", team, query, outcome)
    return result


@mcp.tool()
def read_document(filename: str) -> str:
    """Read one document by filename when the caller's team is allowed to see it."""
    team = _team_or_log("read_document", filename)
    try:
        text = retrieval.read_file(filename, team=team)
    except ValueError:
        audit("read_document", team, filename, "not_found")
        raise
    audit("read_document", team, filename, "found")
    return text


if __name__ == "__main__":
    mcp.run()  # defaults to stdio transport