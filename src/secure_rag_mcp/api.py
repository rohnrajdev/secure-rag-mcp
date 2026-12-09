import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from secure_rag_mcp.agent import answer_question
from secure_rag_mcp.audit import audit
from secure_rag_mcp.auth import team_for_key

load_dotenv(Path(__file__).resolve().parent / ".env")

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="secure-rag")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


class AskRequest(BaseModel):
    query: str = Field(min_length=1)


def _bearer(authorization: str | None) -> str:
    if not authorization:
        return ""
    scheme, _, key = authorization.partition(" ")
    if scheme.lower() != "bearer" or not key.strip():
        return ""
    return key.strip()


@app.post("/ask")
def ask(body: AskRequest, authorization: str | None = Header(default=None)) -> dict:
    query = " ".join(body.query.split())
    key = _bearer(authorization)
    team = team_for_key(key) if key else None
    if team is None:
        audit("ask", "unknown", query, "unauthorized")
        raise HTTPException(status_code=401, detail="Invalid API key")

    result = answer_question(body.query, team=team)
    outcome = "not_found" if not result["citations"] else "answered"
    audit("ask", team, query, outcome)
    return result


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run(
        app,
        host=os.environ.get("RAG_HOST", "127.0.0.1"),
        port=int(os.environ.get("RAG_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
