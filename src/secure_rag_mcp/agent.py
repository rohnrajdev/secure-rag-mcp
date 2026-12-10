import os
import re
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
        temperature=0,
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
        "Reply yes or no. Reply yes if any source states a fact that answers the question, "
        "including a range that contains a number asked about. "
        "Reply no only when no source contains that fact.\n\n"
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


def _omitted_sentences(question: str, answer: str, hits: list[dict]) -> list[str]:
    """Sentences in the best sections whose figures the answer left out."""
    terms = [word for word in re.findall(r"[a-z0-9]+", question.lower()) if len(word) > 3]
    haystack = answer.replace(",", "").lower()
    kept = []
    for index, hit in enumerate(hits[:2]):
        for sentence in re.split(r"(?<=[.])\s+", hit["text"].strip()):
            figures = re.findall(r"\d[\d,]*", sentence)
            if not figures or not any(figure.replace(",", "") not in haystack for figure in figures):
                continue
            if index > 0 and terms and not any(term in sentence.lower() for term in terms):
                continue
            kept.append(sentence.strip())
    return kept[:2]


def _answer(state: AgentState) -> dict:
    citations = _citations(state["hits"])
    prompt = (
        "Answer from the sources only. Cite them as [1], [2]. "
        "From the best matching section, quote the sentences that answer the question. "
        "Do not shorten that section to a single figure. "
        "If an amount in the question falls inside a range, apply that range. "
        "The exact amount does not have to be written out, so do not answer \"I don't know\" for that reason. "
        "If the sources also state a second time for a related step, include it and say what it is for. "
        "If nothing in the sources answers the question, say exactly: I don't know.\n\n"
        f"Sources:\n{_context(citations)}\n\nQuestion: {state['original']}"
    )
    reply = _message_text(_chat().invoke(prompt)).strip()
    omitted = _omitted_sentences(state["original"], reply, state["hits"])
    if omitted:
        reply = reply.rstrip() + "\n" + "\n".join(omitted)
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


def answer_question(query: str, top_k: int = 4, team: str | None = None) -> dict:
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
