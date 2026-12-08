import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("LISTENLAB_DATA", ROOT / "data")).resolve()
MODELS = Path(os.environ.get("LISTENLAB_MODELS", ROOT / ".models")).resolve()
WHISPER_MODEL = os.environ.get("LISTENLAB_WHISPER", "small")
ASR_THREADS = max(1, int(os.environ.get("LISTENLAB_ASR_THREADS", "2")))
ADMIN_KEY = os.environ.get("LISTENLAB_ADMIN_KEY", "")
OLLAMA_MODEL = os.environ.get("LISTENLAB_OLLAMA_MODEL", "")
OLLAMA_URL = os.environ.get("LISTENLAB_OLLAMA_URL", "http://127.0.0.1:11434")
MAX_UPLOAD = 200 * 1024 * 1024
MAX_SECONDS = 2 * 60 * 60
DEMO_COURSE = "neural-networks"
AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm", ".mp4"}
