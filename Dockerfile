FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src

RUN uv sync --frozen --no-dev --no-install-project

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH="/app/src" \
    RAG_HOST=0.0.0.0 \
    RAG_PORT=8000

EXPOSE 8000
CMD ["python", "-m", "secure_rag_mcp.api"]
