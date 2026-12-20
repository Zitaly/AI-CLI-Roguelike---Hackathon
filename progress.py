"""What carries over between runs: which boss endings you've seen (a kill, mercy, talking it down).
Seeing all three opens the way to the Dungeon Heart. Saved as JSON at settings.PROGRESS_FILE."""

import json
from pathlib import Path

import settings

ENDINGS = ("won", "spared", "persuaded")


def path():
    return Path(settings.PROGRESS_FILE).expanduser()


def load():
    """The saved progress, or a fresh record if there's none (or it can't be read)."""
    try:
        data = json.loads(path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def endings_seen():
    return set(load().get("endings", [])) & set(ENDINGS)


def record_ending(outcome):
    """Remember a boss ending. Returns True if it was the first time. Never fails the game over a file."""
    if outcome not in ENDINGS:
        return False
    data = load()
    seen = set(data.get("endings", []))
    if outcome in seen:
        return False
    data["endings"] = sorted(seen | {outcome})
    try:
        path().write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        return False
    return True
