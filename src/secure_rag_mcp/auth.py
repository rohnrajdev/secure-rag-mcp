import base64
import hmac
import os
import secrets

TEAMS = ("hr", "finance", "all")


def configured_keys() -> dict[str, str]:
    """Map an API key to a team. RAG_API_KEYS is `team:key,team:key`."""
    found = {}
    for item in os.environ.get("RAG_API_KEYS", "").split(","):
        item = item.strip()
        if ":" not in item:
            continue
        team, key = item.split(":", 1)
        team, key = team.strip(), key.strip()
        if team and key:
            found[key] = team
    return found


def team_for_key(key: str) -> str | None:
    for stored, team in configured_keys().items():
        if hmac.compare_digest(stored, key):
            return team
    return None


def allowed_teams(team: str) -> set[str]:
    """A caller sees company-wide documents plus their own team's documents."""
    if team == "all":
        return {"all"}
    return {"all", team}


def make_team_key(team: str) -> str:
    """A fresh url-safe key. The team is recorded in the server map, not decoded from the key."""
    if team not in TEAMS:
        raise ValueError(f"Unknown team: {team}")
    raw = f"{team}:{secrets.token_urlsafe(18)}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def make_team_keys() -> dict[str, str]:
    return {team: make_team_key(team) for team in TEAMS}


def install_team_keys(keys: dict[str, str]) -> None:
    """Use these keys for this process only. Nothing is written to disk."""
    os.environ["RAG_API_KEYS"] = ",".join(f"{team}:{key}" for team, key in keys.items())


def key_label(team: str, key: str) -> str:
    """Team plus a short fingerprint. The full key stays off the screen."""
    return f"API key for {team} ({key[:4]}…{key[-4:]})"


def team_filter(team: str) -> dict:
    allowed = allowed_teams(team)
    if len(allowed) == 1:
        return {"team": "all"}
    return {"$or": [{"team": name} for name in sorted(allowed)]}
