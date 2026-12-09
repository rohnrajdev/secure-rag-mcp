import json
import logging
import os
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from secure_rag_mcp.agent import answer_question
from secure_rag_mcp.audit import audit
from secure_rag_mcp.auth import configured_keys, key_label, team_for_key

load_dotenv(Path(__file__).resolve().parent / ".env")

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="secure-rag")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

demo_finished = threading.Event()
_demo_rows: list[dict] = []
_demo_path: Path | None = None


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


class DemoResult(BaseModel):
    number: int
    answer: str = ""
    citations: list[dict] = Field(default_factory=list)


def _demo_enabled() -> bool:
    if os.environ.get("RAG_DEMO") == "1":
        return True
    raise HTTPException(status_code=404, detail="Not Found")


def _answer_key():
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from eval.questions import load_cases, score_case

    return load_cases, score_case


def _keys_by_team() -> dict[str, str]:
    return {team: key for key, team in configured_keys().items()}


@app.get("/demo/questions")
def demo_questions() -> dict:
    _demo_enabled()
    load_cases, _score = _answer_key()
    keys = _keys_by_team()
    questions = []
    for case in load_cases():
        key = keys[case["team"]]
        questions.append(
            {
                "number": case["number"],
                "team": case["team"],
                "question": case["question"],
                "label": key_label(case["team"], key),
                "key": key,
            }
        )
    return {"pause": float(os.environ.get("DEMO_PAUSE", "8")), "questions": questions}


@app.post("/demo/result")
def demo_result(body: DemoResult) -> dict:
    _demo_enabled()
    load_cases, score_case = _answer_key()
    case = next(item for item in load_cases() if item["number"] == body.number)
    cited = [item.get("file", "") for item in body.citations if isinstance(item, dict)]
    scored = score_case(case, body.answer, cited)
    row = {
        "number": case["number"],
        "part": case["part"],
        "team": case["team"],
        "question": case["question"],
        "expected": case["expected"],
        "correct": scored["correct"],
        "answer_ok": scored["answer_ok"],
        "citation_ok": scored["citation_ok"],
        "cited": scored["cited"],
        "answer": body.answer,
    }
    _demo_rows.append(row)
    _write_demo_results()
    return {"correct": row["correct"]}


@app.post("/demo/finished")
def mark_demo_finished() -> dict:
    _demo_enabled()
    path = _write_demo_results()
    demo_finished.set()
    return {"stored": str(path) if path else ""}


def _write_demo_results() -> Path | None:
    global _demo_path
    if not _demo_rows:
        return None
    if _demo_path is None:
        folder = Path(os.environ.get("DEMO_RESULTS_DIR") or Path(__file__).resolve().parents[2] / "eval" / "results")
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        _demo_path = folder / f"ui-{stamp}.json"
    correct = sum(1 for row in _demo_rows if row["correct"])
    payload = {
        "created": _demo_path.stem.removeprefix("ui-"),
        "keys": {team: key_label(team, key) for team, key in _keys_by_team().items()},
        "summary": {"questions": len(_demo_rows), "correct": correct, "answer_accuracy": f"{correct}/{len(_demo_rows)}"},
        "rows": _demo_rows,
    }
    _demo_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return _demo_path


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
