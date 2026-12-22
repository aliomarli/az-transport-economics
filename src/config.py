"""Paths, constants and database URL."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"
FIGURES = ROOT / "reports" / "figures"
PROCESSED = ROOT / "data" / "processed"

# SQLite by default so the pipeline runs with no server.
# Point DATABASE_URL at PostgreSQL to use that instead, for example:
#   export DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/az_transport
DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{ROOT / 'data' / 'transport.db'}")

BASE_YEAR = 2019          # pre-pandemic baseline for recovery indices
CPI_BASE_YEAR = 2020      # first year with a CPI observation
COVID_YEARS = (2020, 2021)

# Mode metadata loaded into dim_mode.
MODES = {
    "railway": {"label": "Railway", "is_road": 0, "is_urban": 0},
    "sea":     {"label": "Sea",     "is_road": 0, "is_urban": 0},
    "air":     {"label": "Air",     "is_road": 0, "is_urban": 0},
    "metro":   {"label": "Metro",   "is_road": 0, "is_urban": 1},
    "bus":     {"label": "Bus",     "is_road": 1, "is_urban": 1},
    "taxi":    {"label": "Taxi",    "is_road": 1, "is_urban": 1},
}

# Sea carries 18-28 thousand passengers a year and its revenue is erratic, so its
# derived yield is meaningless. Excluded from elasticity work only.
ELASTICITY_EXCLUDE = ("sea",)
