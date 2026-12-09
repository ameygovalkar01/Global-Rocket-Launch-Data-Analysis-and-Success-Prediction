"""Shared configuration and directory paths for the Launch Analytics backend."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

FRONTEND_DIR = ROOT_DIR / "frontend"
DATA_DIR = ROOT_DIR / "data"
DATA_RAW_DIR = DATA_DIR / "raw"
DATA_SNAPSHOTS_DIR = DATA_DIR / "snapshots"
MODELS_DIR = ROOT_DIR / "models"
REPORTS_DIR = ROOT_DIR / "reports"

LAUNCHES_CLEAN_PATH = DATA_DIR / "launches_clean.csv"
ORG_GROUPS_PATH = DATA_RAW_DIR / "org_groups.csv"
SITES_RAW_PATH = DATA_RAW_DIR / "sites_raw.csv"
SAMPLE_LAUNCHES_PATH = FRONTEND_DIR / "data" / "sample" / "launches.json"
KAGGLE_JSON_PATH = FRONTEND_DIR / "data" / "kaggle" / "launches.json"
SAMPLE_EXTERNAL_PATH = FRONTEND_DIR / "data" / "sample" / "external.json"

NASA_API_KEY = os.getenv("NASA_API_KEY", "DEMO_KEY").strip() or "DEMO_KEY"
LAUNCH_CSV_PATH = os.getenv("LAUNCH_CSV_PATH", "").strip()
