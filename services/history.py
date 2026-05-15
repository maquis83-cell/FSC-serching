import json
import os
from datetime import datetime

from config import HISTORY_FILE, MAX_HISTORY


def load_history() -> list[dict]:
    if not HISTORY_FILE.exists():
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def _save_history(history: list[dict]) -> None:
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history[:MAX_HISTORY], f, ensure_ascii=False, indent=2)


def add_to_history(fsc_code: str, company_name: str | None) -> None:
    history = load_history()
    history = [h for h in history if h["fsc_code"] != fsc_code]
    history.insert(
        0,
        {
            "fsc_code": fsc_code,
            "queried_at": datetime.utcnow().isoformat() + "Z",
            "company_name": company_name or "",
        },
    )
    _save_history(history)


def delete_history_entry(fsc_code: str) -> None:
    history = [h for h in load_history() if h["fsc_code"] != fsc_code]
    _save_history(history)


def clear_history() -> None:
    _save_history([])
