import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

MODEL_NAME: str = os.environ.get(
    "MODEL_NAME", "mlx-community/whisper-large-v3-turbo"
)

STORAGE_DIR = BASE_DIR / "storage"
AUDIO_DIR = STORAGE_DIR / "audio"
EXPORTS_DIR = STORAGE_DIR / "exports"

# Maximum upload file size in bytes (500 MB)
MAX_UPLOAD_SIZE: int = int(os.environ.get("MAX_UPLOAD_SIZE", str(500 * 1024 * 1024)))

ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".webm", ".mp4"}

CORS_ORIGINS: list[str] = os.environ.get(
    "CORS_ORIGINS", "http://localhost:5173,http://localhost:3000"
).split(",")
