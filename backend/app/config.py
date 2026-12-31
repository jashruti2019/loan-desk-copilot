"""All policy limits, the interest rate and settings live here (one place to change).

Policy source: docs/policy.md. If the policy changes, change the numbers here.
"""

import os
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(REPO_ROOT / ".env")  # reads GROQ_API_KEY etc. from .env if it exists

# ---- Loan terms (policy section 1) ----
ANNUAL_INTEREST_RATE = Decimal("16")       # percent a year, reducing balance

# ---- Rules (policy section 3) ----
MIN_NET_INCOME = Decimal("25000")          # R1: income at least this
MAX_FOIR = Decimal("0.50")                 # R2: FOIR at most this (exactly 50% passes)
MAX_BOUNCES = 2                            # R3: at most this many bounces
MIN_BALANCE_TO_EMI = Decimal("1")          # R4: average balance >= this x new EMI
SLIP_BANK_TOLERANCE = Decimal("0.05")      # R5: slip vs bank salary within 5%
REQUIRED_MONTHS = 6                        # R6: full months of statement needed
EMI_MATCH_TOLERANCE = Decimal("0.01")      # R8: declared EMI matches within 1%

# ---- How facts are read ----
BOUNCE_GROUP_DAYS = 3   # bounce lines this close together are ONE bounce (return + penalty)

# ---- AI (Groq) ----
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_TIMEOUT_SECONDS = 60
GROQ_MAX_RETRIES = 2    # extra tries after a rate limit (429) or timeout
GROQ_MAX_WAIT_SECONDS = 30   # longest rate-limit wait before giving up (the evaluation can wait longer)
# One version per prompt: bump only the prompt you change, so cached answers of the
# other prompts stay valid (the free tier allows only 100 AI requests a day).
PROMPT_VERSIONS = {"salary_slip": "v4", "statement_labels": "v4", "decision_note": "v5"}
AI_CACHE_DIR = Path(os.getenv("AI_CACHE_DIR") or BACKEND_DIR / ".ai_cache")   # saved AI replies (not committed)
AI_CACHE_READ = True    # the evaluation script turns this off for a fresh, honest run
USAGE_LOG = Path(os.getenv("USAGE_LOG") or REPO_ROOT / "logs" / "usage.log")   # tokens per applicant (never the key)
# Writing the cache and the log is optional: on a read-only server (Vercel) both are skipped.

# ---- Files ----
# Sample applicants offered on the screen (dev set only). In the repo they are in data/dev;
# the deployed backend gets a copy in backend/samples at build time (see vercel.json).
SAMPLES_DIR = next((p for p in [REPO_ROOT / "data" / "dev", BACKEND_DIR / "samples"] if p.is_dir()),
                   REPO_ROOT / "data" / "dev")
SAVED_RESULTS_DIR = BACKEND_DIR / "saved_results"   # real results of the frozen version, for the demo
MAX_UPLOAD_TOTAL_BYTES = 4 * 1024 * 1024   # all three files together; Vercel refuses requests over 4.5 MB
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"   # built screens, served by FastAPI in Docker if present
