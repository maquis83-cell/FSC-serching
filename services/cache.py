import json
import os
from datetime import datetime, timedelta

from config import CACHE_DIR, CACHE_TTL_HOURS


def _cache_path(fsc_code: str) -> str:
    safe = fsc_code.replace("-", "_").replace(" ", "_")
    return str(CACHE_DIR / f"{safe}.json")


def get_cache(fsc_code: str) -> dict | None:
    path = _cache_path(fsc_code)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        cached_at = datetime.fromisoformat(data.get("_cached_at", "2000-01-01"))
        if datetime.now() - cached_at > timedelta(hours=CACHE_TTL_HOURS):
            os.remove(path)
            return None
        return data
    except (json.JSONDecodeError, ValueError, OSError):
        return None


def set_cache(fsc_code: str, data: dict) -> None:
    path = _cache_path(fsc_code)
    payload = {**data, "_cached_at": datetime.now().isoformat()}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def clear_all_cache() -> int:
    if not CACHE_DIR.exists():
        return 0
    count = 0
    for fname in CACHE_DIR.iterdir():
        if fname.suffix == ".json":
            fname.unlink()
            count += 1
    return count
