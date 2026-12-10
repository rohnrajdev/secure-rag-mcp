FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./

RUN uv sync --frozen --no-dev --no-install-project

# API and chat UI live in this tree. One process serves both.
COPY src ./src
RUN test -f src/secure_rag_mcp/static/index.html \
    && test -f src/secure_rag_mcp/static/app.js \
    && test -f src/secure_rag_mcp/static/styles.css

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH="/app/src" \
    RAG_HOST=0.0.0.0 \
    RAG_PORT=8000

EXPOSE 8000
CMD ["python", "-m", "secure_rag_mcp.api"]
