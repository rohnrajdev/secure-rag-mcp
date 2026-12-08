import os
from pathlib import Path

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from secure_rag_mcp import retrieval, vectorstore
from secure_rag_mcp.agent import answer_question
from secure_rag_mcp.auth import team_for_key

load_dotenv(Path(__file__).resolve().parent / ".env")

mcp = FastMCP("my-server")


def _caller_team() -> str:
    """Team comes from RAG_API_KEY, never from the tool arguments."""
    team = team_for_key(os.environ.get("RAG_API_KEY", "").strip())
    if team is None:
        raise ValueError("Unauthorized")
    return team


@mcp.tool()
def list_documents() -> list[str]:
    """List documents the caller's team is allowed to see."""
    return retrieval.list_files(team=_caller_team())


@mcp.tool()
def search_documents(query: str, top_k: int = 3) -> list[dict]:
    """Semantic search over documents the caller's team is allowed to see."""
    return vectorstore.search(query, top_k, team=_caller_team())


@mcp.tool()
def ask_documents(query: str, top_k: int = 3) -> dict:
    """Answer a question from documents the caller's team is allowed to see."""
    return answer_question(query, top_k=top_k, team=_caller_team())


@mcp.tool()
def read_document(filename: str) -> str:
    """Read one document by filename when the caller's team is allowed to see it."""
    return retrieval.read_file(filename, team=_caller_team())


if __name__ == "__main__":
    mcp.run()  # defaults to stdio transport