import hmac
import os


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


def team_filter(team: str) -> dict:
    allowed = allowed_teams(team)
    if len(allowed) == 1:
        return {"team": "all"}
    return {"$or": [{"team": name} for name in sorted(allowed)]}
