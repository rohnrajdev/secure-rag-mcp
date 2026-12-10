import logging
from datetime import datetime, timezone

_log = logging.getLogger("secure_rag_mcp.audit")
_log.setLevel(logging.INFO)
if not _log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _log.addHandler(_handler)
_log.propagate = False


def audit(tool: str, team: str, query: str, outcome: str) -> None:
    """Record one call. Never include an API key or document text."""
    when = datetime.now(timezone.utc).isoformat(timespec="seconds")
    safe_query = " ".join(query.split())
    _log.info(
        "time=%s team=%s tool=%s query=%s outcome=%s",
        when,
        team,
        tool,
        safe_query,
        outcome,
    )
