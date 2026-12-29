"""Shared settings and folder paths for SaveDesk."""

from pathlib import Path

# Synthetic portfolio
SEED = 42
N_ACCOUNTS = 60
WEEKS = 12

# Dates (ISO format). Both are Mondays.
# AS_OF_DATE is "today" everywhere. Do not use the system clock.
LAST_WEEK_START = "2026-12-14"
AS_OF_DATE = "2026-12-21"

# Price in USD per rooftop per month, in expansion ladder order.
# Rows A9 (Sales, Service) and A10 (the rest) in docs/ASSUMPTIONS.md.
AGENT_PRICES = {
    "Merchandising": 600,
    "Sales": 1250,
    "Service": 1250,
    "Recall": 500,
    "Reputation": 400,
    "Managed Contact Service": 2500,
}

# Pause between NHTSA requests, in seconds
NHTSA_SLEEP_SEC = 1.0

# Folders
ROOT_DIR = Path(__file__).resolve().parent.parent

ASSETS_DIR = ROOT_DIR / "assets"
SITE_DATA_DIR = ROOT_DIR / "site_data"
SRC_DIR = ROOT_DIR / "src"

DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
RAW_NHTSA_DIR = RAW_DIR / "nhtsa"
PROCESSED_DIR = DATA_DIR / "processed"
SYNTHETIC_DIR = DATA_DIR / "synthetic"

OUTPUTS_DIR = ROOT_DIR / "outputs"
REVIEWS_DIR = OUTPUTS_DIR / "reviews"
SAVE_PLANS_DIR = OUTPUTS_DIR / "save_plans"
EXPANSION_DIR = OUTPUTS_DIR / "expansion"

DOCS_DIR = ROOT_DIR / "docs"
PROMPTS_DIR = ROOT_DIR / "prompts"
CLAUDE_SKILLS_DIR = PROMPTS_DIR / "claude_skills"
TESTS_DIR = ROOT_DIR / "tests"
PRIVATE_DIR = ROOT_DIR / "private"
