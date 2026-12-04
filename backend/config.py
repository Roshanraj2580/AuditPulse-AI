from pathlib import Path
import os
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
GENERATED_DIR = DATA_DIR / "generated"
POLICIES_DIR = DATA_DIR / "policies"
FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"
DB_PATH = GENERATED_DIR / "auditpulse.duckdb"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

# Approval thresholds (INR) aligned with procurement SOP
L1_APPROVAL_LIMIT = 50_000.0
L2_APPROVAL_LIMIT = 100_000.0
L3_VP_APPROVAL_LIMIT = 500_000.0
