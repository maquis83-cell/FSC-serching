from pathlib import Path

# dotenv는 로컬 개발 편의용 — Cloud 환경에서 미설치여도 동작
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = DATA_DIR / "cache"
HISTORY_DIR = DATA_DIR / "history"
LOG_DIR = DATA_DIR / "logs"

for _d in [CACHE_DIR, HISTORY_DIR, LOG_DIR]:
    _d.mkdir(parents=True, exist_ok=True)

MAX_RETRIES = 3
TIMEOUT = 5.0
RETRY_INTERVAL = 1.0

CACHE_TTL_HOURS = 24
MAX_HISTORY = 50

HISTORY_FILE = HISTORY_DIR / "history.json"
