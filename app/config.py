import os
import sys
from pathlib import Path

# Base Directory
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

# Strict Enforcement: APAAR_HMAC_KEY must be set in the environment
HMAC_KEY_ENV_VAR = "APAAR_HMAC_KEY"
APAAR_HMAC_KEY = os.environ.get(HMAC_KEY_ENV_VAR)

if not APAAR_HMAC_KEY or len(APAAR_HMAC_KEY.strip()) == 0:
    sys.stderr.write(
        f"CRITICAL ERROR: {HMAC_KEY_ENV_VAR} environment variable is missing or empty.\n"
        "The application strictly refuses to start without a valid HMAC secret key for APAAR tokenization.\n"
    )
    raise RuntimeError(f"CRITICAL ERROR: {HMAC_KEY_ENV_VAR} environment variable is missing or empty.")

# Session Security
SESSION_COOKIE_NAME = "aicte_portal_session"
SESSION_SECRET = os.environ.get("SESSION_SECRET", "aicte_insecure_default_session_secret_change_me")
CSRF_SECRET = os.environ.get("CSRF_SECRET", "aicte_csrf_secret_salt_2026")

# Database Configuration
DB_PATH = DATA_DIR / "portal.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"

# Application Constants
ACADEMIC_YEAR = "2026-2027"
MAX_UPLOAD_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB
MAX_UPLOAD_ROWS = 15000
PROVISIONAL_DAYS_DEFAULT = 30
