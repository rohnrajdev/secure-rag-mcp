# secure-rag-mcp

Company knowledge assistant. It answers from the policy documents in this repo, cites the file and section, and only returns documents the caller's team is allowed to see.

## What you need

- Python 3.14 and [uv](https://docs.astral.sh/uv/)
- [Ollama](https://ollama.com/) running locally, with `llama3.1` and `nomic-embed-text` pulled
- Docker, only if you start the API with `docker compose up`

## Setup

```bash
uv sync
```

Create `src/secure_rag_mcp/.env` (this file is gitignored):

```
OLLAMA_MODEL=llama3.1:latest
OLLAMA_EMBED_MODEL=nomic-embed-text
OLLAMA_BASE_URL=http://localhost:11434
RAG_API_KEYS=hr:<hr-key>,finance:<finance-key>,all:<all-key>
RAG_API_KEY=<one of those keys>
```

`RAG_API_KEYS` is the map the HTTP API uses. `RAG_API_KEY` is the single key for the MCP process, and it selects that process's team. A team sees documents tagged `all` plus its own. The `all` key sees only company-wide documents. The team is read from each file's header, not from the filename.

Build the index once:

```bash
uv run python -c "from pathlib import Path; from dotenv import load_dotenv; load_dotenv('src/secure_rag_mcp/.env'); from secure_rag_mcp.vectorstore import index_documents; print(index_documents())"
```

## Run the API

```bash
uv run secure-rag-api
```

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H "Authorization: Bearer <key>" \
  -H "Content-Type: application/json" \
  -d '{"query": "How many days of annual leave do full-time employees get?"}'
```

Interactive docs are at `http://127.0.0.1:8000/docs`. `GET /` has no route.

The same API in Docker, with Ollama still on the host:

```bash
docker compose up
```

## Run the MCP server

```bash
uv run mcp dev src/secure_rag_mcp/server.py
```

Tools: `list_documents`, `search_documents`, `ask_documents`, `read_document`. None of them takes a team argument. A restricted file and a missing file both return "File not found or type not allowed".

## Agent graph

```mermaid
flowchart TD
  startNode[Start] --> route[Route]
  route -->|greeting| refuse[Refuse]
  route -->|question| retrieve[Retrieve]
  retrieve -->|no chunks and no rewrite yet| rewrite[Rewrite query once]
  retrieve -->|chunks| grade[Grade relevance]
  grade -->|yes| answer[Answer with citations]
  grade -->|no and no rewrite yet| rewrite
  grade -->|no after rewrite| refuse
  rewrite --> retrieve
  retrieve -->|still empty after rewrite| refuse
  answer --> finishNode[End]
  refuse --> finishNode
```

Route skips search for a greeting. Retrieve searches only that team's chunks. Grade asks the model if those chunks answer the question. A miss is rewritten once and searched again. A second miss returns "I don't know." with an empty citation list.

## Logs

Each API and MCP call prints one line to stderr: time, team, tool, query, and outcome. The line does not include the API key or document text.

## Evaluation

See [EVALUATION.md](EVALUATION.md). Ask every question from the answer key in the chat UI, switching the API key for hr, finance, and all:

```bash
uv run python eval/ui_demo.py
```

Record that browser run with `./scripts/record_demo.sh`.
