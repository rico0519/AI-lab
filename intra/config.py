import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("INTRA_DATA", str(ROOT / "data"))).resolve()
DEMO = os.getenv("INTRA_DEMO", "1") == "1"
SECURE_COOKIE = os.getenv("INTRA_SECURE_COOKIE", "0") == "1"
OLLAMA_MODEL = os.getenv("INTRA_OLLAMA_MODEL", "")
OLLAMA_URL = os.getenv("INTRA_OLLAMA_URL", "http://127.0.0.1:11434")
COURSE_TITLE = "神經網路與應用"
SESSION_SECONDS = 12 * 60 * 60
