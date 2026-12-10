import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("INTRA_DATA", str(ROOT / "data"))).resolve()
DEMO = os.getenv("INTRA_DEMO", "1") == "1"
SECURE_COOKIE = os.getenv("INTRA_SECURE_COOKIE", "0") == "1"
COLAB_EMBED = os.getenv("INTRA_COLAB_EMBED", "0") == "1"
OLLAMA_MODEL = os.getenv("INTRA_OLLAMA_MODEL", "")
OLLAMA_URL = os.getenv("INTRA_OLLAMA_URL", "http://127.0.0.1:11434")
APP_NAME = "Intra 企業知識助理"
SESSION_SECONDS = 12 * 60 * 60
