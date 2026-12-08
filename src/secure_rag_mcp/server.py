from pathlib import Path

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from secure_rag_mcp import retrieval, vectorstore
from secure_rag_mcp.agent import answer_question

load_dotenv(Path(__file__).resolve().parent / ".env")

mcp = FastMCP("my-server")

@mcp.tool()
def list_documents() -> list[str]:
    """List all documents available in the knowledge base."""
    return retrieval.list_files()


@mcp.tool()
def search_documents(query: str, top_k: int = 3) -> list[dict]:
    """Semantic search over the knowledge base. Returns the most relevant
    text chunks. Use this before answering questions about the documents."""
    return vectorstore.search(query, top_k)


@mcp.tool()
def ask_documents(query: str, top_k: int = 3) -> dict:
    """Answer a question from the knowledge base and return the citations."""
    return answer_question(query, top_k=top_k)


@mcp.tool()
def read_document(filename: str) -> str:
    """Read the full contents of one document by its filename."""
    return retrieval.read_file(filename)

@mcp.tool()
def reindex_documents() -> dict:
    """Re-scan the documents folder and update the vector index."""
    return vectorstore.index_documents()


@mcp.resource("greeting://{name}")
def greeting(name: str) -> str:
    """Get a personalized greeting."""
    return f"Hello, {name}!"

@mcp.prompt()
def review_code(code: str) -> str:
    """Prompt template for code review."""
    return f"Please review this code:\n\n{code}"

if __name__ == "__main__":
    mcp.run()  # defaults to stdio transport