import os
from pathlib import Path
from typing import TypedDict

from dotenv import load_dotenv
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph

from secure_rag_mcp import vectorstore

load_dotenv(Path(__file__).resolve().parent / ".env")

_GREETINGS = {"hi", "hello", "hey", "thanks", "thank you"}


class AgentState(TypedDict):
    query: str
    original: str
    top_k: int
    team: str | None
    hits: list[dict]
    relevant: bool
    rewrites: int
    needs_search: bool
    answer: str
    citations: list[dict]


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


def _citations(hits: list[dict]) -> list[dict]:
    return [
        {
            "n": i,
            "file": hit["file"],
            "chunk": hit["chunk"],
            "section": hit["section"],
            "text": hit["text"],
        }
        for i, hit in enumerate(hits, start=1)
    ]


def _context(citations: list[dict]) -> str:
    return "\n\n".join(
        f"[{item['n']}] {item['file']}"
        + (f" — {item['section']}" if item["section"] else "")
        + f"\n{item['text']}"
        for item in citations
    )


def _route(state: AgentState) -> dict:
    text = state["query"].strip().lower().rstrip("!.")
    return {"needs_search": text not in _GREETINGS and len(text) > 2}


def _retrieve(state: AgentState) -> dict:
    hits = vectorstore.search(state["query"], top_k=state["top_k"], team=state.get("team"))
    return {"hits": hits, "relevant": False}


def _grade(state: AgentState) -> dict:
    citations = _citations(state["hits"])
    prompt = (
        "Reply yes or no. Do these sources contain the answer to the question?\n\n"
        f"Sources:\n{_context(citations)}\n\nQuestion: {state['original']}"
    )
    reply = _message_text(_chat().invoke(prompt)).strip().lower()
    return {"relevant": reply.startswith("yes")}


def _rewrite(state: AgentState) -> dict:
    prompt = (
        "Rewrite this search query so it is more likely to match a company policy section. "
        "Reply with only the new query.\n\n"
        f"{state['query']}"
    )
    rewritten = _message_text(_chat().invoke(prompt)).strip().strip('"')
    return {"query": rewritten or state["query"], "rewrites": state["rewrites"] + 1}


def _answer(state: AgentState) -> dict:
    citations = _citations(state["hits"])
    prompt = (
        "Answer the question using only the sources below. "
        "Cite sources as [1], [2]. "
        "If the sources do not contain the answer, say you do not know.\n\n"
        f"Sources:\n{_context(citations)}\n\nQuestion: {state['original']}"
    )
    reply = _message_text(_chat().invoke(prompt))
    return {"answer": reply, "citations": citations}


def _refuse(state: AgentState) -> dict:
    return {"answer": "I don't know.", "citations": []}


def _after_route(state: AgentState) -> str:
    return "retrieve" if state["needs_search"] else "refuse"


def _after_retrieve(state: AgentState) -> str:
    if state["hits"]:
        return "grade"
    return "rewrite" if state["rewrites"] < 1 else "refuse"


def _after_grade(state: AgentState) -> str:
    if state["relevant"]:
        return "answer"
    return "rewrite" if state["rewrites"] < 1 else "refuse"


def _build():
    graph = StateGraph(AgentState)
    graph.add_node("route", _route)
    graph.add_node("retrieve", _retrieve)
    graph.add_node("grade", _grade)
    graph.add_node("rewrite", _rewrite)
    graph.add_node("answer", _answer)
    graph.add_node("refuse", _refuse)
    graph.add_edge(START, "route")
    graph.add_conditional_edges("route", _after_route, ["retrieve", "refuse"])
    graph.add_conditional_edges("retrieve", _after_retrieve, ["grade", "rewrite", "refuse"])
    graph.add_conditional_edges("grade", _after_grade, ["answer", "rewrite", "refuse"])
    graph.add_edge("rewrite", "retrieve")
    graph.add_edge("answer", END)
    graph.add_edge("refuse", END)
    return graph.compile()


_graph = _build()


def answer_question(query: str, top_k: int = 3, team: str | None = None) -> dict:
    """Route, retrieve, grade, rewrite once if needed, then answer or refuse."""
    result = _graph.invoke(
        {
            "query": query,
            "original": query,
            "top_k": top_k,
            "team": team,
            "hits": [],
            "relevant": False,
            "rewrites": 0,
            "needs_search": True,
            "answer": "",
            "citations": [],
        }
    )
    return {"answer": result["answer"], "citations": result["citations"]}
