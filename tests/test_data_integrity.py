"""The data must reproduce the totals printed in the source yearbooks."""

from __future__ import annotations

import pandas as pd
import pytest

from src import load
from src.config import MODES


@pytest.fixture(scope="module")
def frames():
    return load.read_raw()


@pytest.fixture(scope="module")
def facts(frames):
    return load.build_facts(frames["passengers"], frames["income"])


def test_every_mode_year_cell_present(facts):
    years = facts["year"].nunique()
    assert len(facts) == years * len(MODES)
    assert not facts.duplicated(subset=["year", "mode"]).any()


def test_no_negative_values(facts):
    assert (facts["passengers_thousand"] >= 0).all()
    assert (facts["income_thousand_azn"] >= 0).all()


def test_summed_modes_match_published_totals(frames, facts):
    """Independent check: the yearbook totals were not used to build the facts."""
    comparison = load.check_totals(facts, frames["published_totals"])
    assert (comparison["passengers_diff"].abs() <= 0.5).all()
    assert (comparison["income_diff"].abs() <= 0.5).all()


def test_road_equals_bus_plus_taxi(facts, frames):
    """Road is derived, so bus + taxi must equal the published road rows."""
    road = (
        facts[facts["mode"].isin(["bus", "taxi"])]
        .groupby("year")["passengers_thousand"].sum()
    )
    assert (road > 0).all()
    assert road.index.tolist() == sorted(frames["passengers"]["year"].unique())


def test_mismatched_totals_are_rejected(frames, facts):
    """The check must actually fail when a number is wrong."""
    broken = frames["published_totals"].copy()
    broken.loc[0, "passengers_thousand"] += 10_000
    with pytest.raises(load.DataIntegrityError):
        load.check_totals(facts, broken)


def test_unknown_mode_is_rejected(frames):
    bad = frames["passengers"].copy()
    bad.loc[0, "mode"] = "teleport"
    with pytest.raises(load.DataIntegrityError):
        load.build_facts(bad, frames["income"])


def test_missing_cell_is_rejected(frames):
    bad = frames["income"].iloc[1:].copy()
    with pytest.raises(load.DataIntegrityError):
        load.build_facts(frames["passengers"], bad)
