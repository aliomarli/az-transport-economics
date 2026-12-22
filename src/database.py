"""Database engine and schema management."""

from __future__ import annotations

import logging

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import DATABASE_URL, SQL_DIR

log = logging.getLogger(__name__)


def get_engine(url: str | None = None) -> Engine:
    """Return a SQLAlchemy engine for the configured database."""
    return create_engine(url or DATABASE_URL, future=True)


def _split_statements(script: str) -> list[str]:
    """Split a SQL script into statements, dropping comments and blanks.

    SQLite's DBAPI executes one statement per call, so the scripts are split
    here rather than relying on a driver-specific multi-statement mode.
    """
    cleaned = "\n".join(
        line for line in script.splitlines() if not line.strip().startswith("--")
    )
    return [s.strip() for s in cleaned.split(";") if s.strip()]


def run_script(engine: Engine, filename: str) -> None:
    """Execute every statement in a .sql file under sql/."""
    script = (SQL_DIR / filename).read_text(encoding="utf-8")
    with engine.begin() as conn:
        for statement in _split_statements(script):
            conn.execute(text(statement))
    log.info("ran %s", filename)


def create_schema(engine: Engine) -> None:
    """Drop and recreate tables and views. The pipeline is fully rebuildable."""
    run_script(engine, "01_schema.sql")
    run_script(engine, "02_analysis_views.sql")


def query(engine: Engine, sql: str) -> pd.DataFrame:
    """Run a SELECT and return a DataFrame."""
    with engine.connect() as conn:
        return pd.read_sql_query(text(sql), conn)
