import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BACKEND_ROOT / ".env")

DATA_DIR = PROJECT_ROOT / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
OUTPUTS_DIR = DATA_DIR / "outputs"
TMP_DIR = DATA_DIR / "tmp"
MODELS_DIR = DATA_DIR / "models"
MOTION_CUE_PROVIDER = os.getenv("MOTION_CUE_PROVIDER", "rules").strip().lower()
DOUBAO_BASE_URL = os.getenv("DOUBAO_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3").strip()
DOUBAO_MODEL = os.getenv("DOUBAO_MODEL", "doubao-seed-1-8-251228").strip()
DOUBAO_API_KEY = os.getenv("DOUBAO_API_KEY", "").strip()
try:
    DOUBAO_TIMEOUT_SECONDS = float(os.getenv("DOUBAO_TIMEOUT_SECONDS", "45"))
except ValueError:
    DOUBAO_TIMEOUT_SECONDS = 45.0
try:
    DOUBAO_BATCH_SIZE = max(1, min(20, int(os.getenv("DOUBAO_BATCH_SIZE", "8"))))
except ValueError:
    DOUBAO_BATCH_SIZE = 8

for directory in (DATA_DIR, UPLOADS_DIR, OUTPUTS_DIR, TMP_DIR, MODELS_DIR):
    directory.mkdir(parents=True, exist_ok=True)


def output_dir(job_id: str) -> Path:
    path = OUTPUTS_DIR / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def upload_dir(job_id: str) -> Path:
    path = UPLOADS_DIR / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path
