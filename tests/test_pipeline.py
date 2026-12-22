"""The whole pipeline must run start to finish and agree with itself."""

from __future__ import annotations

import pandas as pd
import pytest
from sqlalchemy import text

from src import load, metrics
from src.database import create_schema, get_engine, query


@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    db = tmp_path_factory.mktemp("db") / "test.db"
    eng = get_engine(f"sqlite:///{db}")
    create_schema(eng)
    load.load_database(eng, load.read_raw())
    return eng


def test_schema_is_rebuildable(engine):
    """Re-running the schema script must not fail on existing objects."""
    create_schema(engine)
    load.load_database(engine, load.read_raw())
    n = query(engine, "SELECT COUNT(*) AS n FROM fact_passenger_year")["n"].item()
    assert n > 0


def test_sql_views_match_python(engine):
    sql = query(engine, "SELECT year, mode, azn_per_passenger FROM v_yield") \
        .sort_values(["year", "mode"]).reset_index(drop=True)
    py = metrics.add_yield(load.build_facts(*[load.read_raw()[k] for k in ("passengers", "income")])) \
        .sort_values(["year", "mode"]).reset_index(drop=True)
    assert len(sql) == len(py)
    assert (sql["azn_per_passenger"] - py["azn_per_passenger"]).abs().max() < 1e-9


def test_road_view_matches_bus_plus_taxi(engine):
    road = query(engine, "SELECT year, passengers_thousand FROM v_road_aggregate") \
        .sort_values("year").reset_index(drop=True)
    leaf = query(engine, """
        SELECT year, SUM(passengers_thousand) AS passengers_thousand
        FROM fact_passenger_year WHERE mode IN ('bus','taxi') GROUP BY year
    """).sort_values("year").reset_index(drop=True)
    assert (road["passengers_thousand"] - leaf["passengers_thousand"]).abs().max() < 1e-9


def test_mode_share_view_sums_to_100(engine):
    shares = query(engine, "SELECT year, SUM(share_pct) AS total FROM v_mode_share GROUP BY year")
    assert (shares["total"] - 100.0).abs().max() < 1e-6


def test_check_constraint_blocks_negative_passengers(engine):
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO fact_passenger_year VALUES (1999, 'bus', -5, 10)"
            ))
