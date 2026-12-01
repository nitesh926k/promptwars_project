from pathlib import Path
import os
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

STORAGE_DIR = Path(os.getenv("STORAGE_DIR", str(BASE_DIR))).expanduser().resolve()
USING_CUSTOM_STORAGE_DIR = bool(os.getenv("STORAGE_DIR", "").strip())

DATA_DIR = STORAGE_DIR / "data"
UPLOAD_DIR = STORAGE_DIR / "uploads"
OUTPUT_DIR = STORAGE_DIR / "outputs"
MODELS_DIR = BASE_DIR / "models"

for directory in (DATA_DIR, UPLOAD_DIR, OUTPUT_DIR, MODELS_DIR):
    directory.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "disaster_intel.db"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"

BACKEND_HOST = os.getenv("BACKEND_HOST", "127.0.0.1").strip()
BACKEND_PORT = int(os.getenv("BACKEND_PORT", "8000"))

DEFAULT_CORS_ORIGINS = (
    "https://promptwars-project-coral.vercel.app,"
    "http://localhost:5173,"
    "http://127.0.0.1:5173"
)

CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(",")
    if origin.strip()
]
if "https://promptwars-project-coral.vercel.app" not in CORS_ORIGINS:
    CORS_ORIGINS.append("https://promptwars-project-coral.vercel.app")

MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "100"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".geotiff"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv"}
ALLOWED_GEO_EXTENSIONS = {".tif", ".tiff", ".geotiff", ".geojson", ".json"}
ALL_ALLOWED_EXTENSIONS = (
    ALLOWED_IMAGE_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS | ALLOWED_GEO_EXTENSIONS
)
