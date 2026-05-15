import json
import logging
import os
from datetime import datetime

from config import LOG_DIR


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        fh = logging.FileHandler(LOG_DIR / "app.log", encoding="utf-8")
        fh.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        logger.addHandler(fh)
    return logger


def log_lookup(
    fsc_code: str,
    result_status: str,
    cache_hit: bool,
    response_time_ms: int,
    user_id: str = "internal",
) -> None:
    entry = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "user_id": user_id,
        "fsc_code": fsc_code,
        "result_status": result_status,
        "cache_hit": cache_hit,
        "response_time_ms": response_time_ms,
    }
    _append_jsonl(LOG_DIR / "lookup.jsonl", entry)


def log_error(
    fsc_code: str,
    error_code: str,
    error_message: str,
    retry_count: int = 0,
    user_id: str = "internal",
) -> None:
    entry = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "user_id": user_id,
        "fsc_code": fsc_code,
        "error_code": error_code,
        "error_message": error_message,
        "retry_count": retry_count,
    }
    _append_jsonl(LOG_DIR / "errors.jsonl", entry)


def _append_jsonl(path, entry: dict) -> None:
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass
