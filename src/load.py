"""Read the CSVs, validate them, and load the database."""

from __future__ import annotations

import logging

import pandas as pd
from sqlalchemy.engine import Engine

from .config import DATA_RAW, MODES

log = logging.getLogger(__name__)


class DataIntegrityError(Exception):
    """Raised when the raw data fails a validation check."""


def read_raw() -> dict[str, pd.DataFrame]:
    """Load every raw CSV into a DataFrame."""
    names = ["passengers", "income", "published_totals", "road_passenger_km", "cpi"]
    frames = {n: pd.read_csv(DATA_RAW / f"{n}.csv") for n in names}
    log.info("read %d raw files", len(frames))
    return frames


def build_facts(passengers: pd.DataFrame, income: pd.DataFrame) -> pd.DataFrame:
    """Join passengers and income into the fact table grain (year, mode)."""
    facts = passengers.merge(income, on=["year", "mode"], how="outer", validate="1:1")
    missing = facts[facts.isna().any(axis=1)]
    if not missing.empty:
        raise DataIntegrityError(
            f"passengers and income do not cover the same (year, mode) cells:\n{missing}"
        )
    unknown = set(facts["mode"]) - set(MODES)
    if unknown:
        raise DataIntegrityError(f"unknown modes in raw data: {sorted(unknown)}")
    return facts.sort_values(["year", "mode"]).reset_index(drop=True)


def check_totals(facts: pd.DataFrame, published: pd.DataFrame, tol: float = 0.5) -> pd.DataFrame:
    """Re-add the leaf modes and compare with the totals printed in the yearbook.

    The yearbook prints totals that were not used to build the fact table, so
    reproducing them is independent evidence that the figures were transcribed
    correctly. Returns the comparison; raises if any year is off by more than
    ``tol`` (half a unit, i.e. rounding).
    """
    summed = (
        facts.groupby("year")[["passengers_thousand", "income_thousand_azn"]]
        .sum()
        .reset_index()
    )
    merged = summed.merge(published, on="year", suffixes=("_summed", "_published"))
    merged["passengers_diff"] = (
        merged["passengers_thousand_summed"] - merged["passengers_thousand_published"]
    )
    merged["income_diff"] = (
        merged["income_thousand_azn_summed"] - merged["income_thousand_azn_published"]
    )

    bad = merged[
        (merged["passengers_diff"].abs() > tol) | (merged["income_diff"].abs() > tol)
    ]
    if not bad.empty:
        raise DataIntegrityError(
            f"summed modes do not match published totals:\n{bad.to_string(index=False)}"
        )
    log.info("totals check passed for %d years", len(merged))
    return merged


def load_database(engine: Engine, frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Validate and write every table. Returns the validated fact table."""
    facts = build_facts(frames["passengers"], frames["income"])
    check_totals(facts, frames["published_totals"])

    dim = pd.DataFrame(
        [{"mode": m, **meta} for m, meta in MODES.items()]
    )[["mode", "label", "is_road", "is_urban"]]

    with engine.begin() as conn:
        dim.to_sql("dim_mode", conn, if_exists="append", index=False)
        facts.to_sql("fact_passenger_year", conn, if_exists="append", index=False)
        frames["published_totals"].to_sql("published_totals", conn, if_exists="append", index=False)
        frames["road_passenger_km"].to_sql("road_passenger_km", conn, if_exists="append", index=False)
        frames["cpi"].to_sql("cpi", conn, if_exists="append", index=False)

    log.info("loaded %d fact rows across %d years", len(facts), facts["year"].nunique())
    return facts
