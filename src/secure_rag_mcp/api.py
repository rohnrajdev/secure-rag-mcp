import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from secure_rag_mcp.agent import answer_question
from secure_rag_mcp.auth import team_for_key

load_dotenv(Path(__file__).resolve().parent / ".env")

log = logging.getLogger("secure_rag_mcp.api")

app = FastAPI(title="secure-rag")


class AskRequest(BaseModel):
    query: str = Field(min_length=1)


def _bearer(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing API key")
    scheme, _, key = authorization.partition(" ")
    if scheme.lower() != "bearer" or not key.strip():
        raise HTTPException(status_code=401, detail="Missing API key")
    return key.strip()


@app.post("/ask")
def ask(body: AskRequest, authorization: str | None = Header(default=None)) -> dict:
    key = _bearer(authorization)
    team = team_for_key(key)
    query = body.query.replace("\n", " ")
    if team is None:
        log.info("tool=ask team=unknown outcome=unauthorized query=%s", query)
        raise HTTPException(status_code=401, detail="Invalid API key")

    result = answer_question(body.query, team=team)
    outcome = "not_found" if not result["citations"] else "answered"
    log.info("tool=ask team=%s outcome=%s query=%s", team, outcome, query)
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
