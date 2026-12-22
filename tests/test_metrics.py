"""Unit tests for the derived metrics and the revenue decomposition."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import analysis, metrics


@pytest.fixture
def toy():
    return pd.DataFrame(
        {
            "year": [2019, 2019, 2020, 2020],
            "mode": ["bus", "taxi", "bus", "taxi"],
            "passengers_thousand": [1000.0, 100.0, 500.0, 50.0],
            "income_thousand_azn": [400.0, 300.0, 250.0, 200.0],
        }
    )


def test_cpi_index_compounds():
    cpi = pd.DataFrame({"year": [2020, 2021, 2022], "cpi_inflation_pct": [2.0, 10.0, 5.0]})
    out = metrics.cpi_index(cpi, base_year=2020)
    assert out.loc[out.year == 2020, "cpi_index"].item() == pytest.approx(100.0)
    assert out.loc[out.year == 2021, "cpi_index"].item() == pytest.approx(110.0)
    assert out.loc[out.year == 2022, "cpi_index"].item() == pytest.approx(115.5)


def test_cpi_index_rejects_missing_base():
    cpi = pd.DataFrame({"year": [2021], "cpi_inflation_pct": [5.0]})
    with pytest.raises(ValueError):
        metrics.cpi_index(cpi, base_year=2020)


def test_yield_is_azn_per_passenger(toy):
    out = metrics.add_yield(toy)
    bus19 = out[(out.year == 2019) & (out["mode"] == "bus")]["azn_per_passenger"].item()
    assert bus19 == pytest.approx(0.4)


def test_real_yield_deflates(toy):
    cpi = metrics.cpi_index(
        pd.DataFrame({"year": [2019, 2020], "cpi_inflation_pct": [0.0, 25.0]}), base_year=2019
    )
    out = metrics.add_real_yield(metrics.add_yield(toy), cpi)
    bus20 = out[(out.year == 2020) & (out["mode"] == "bus")]
    # nominal 0.5 at index 125 -> 0.4 in base-year prices
    assert bus20["real_azn_per_passenger"].item() == pytest.approx(0.4)


def test_real_yield_is_nan_without_cpi(toy):
    cpi = metrics.cpi_index(
        pd.DataFrame({"year": [2019], "cpi_inflation_pct": [0.0]}), base_year=2019
    )
    out = metrics.add_real_yield(metrics.add_yield(toy), cpi)
    assert out[out.year == 2020]["real_azn_per_passenger"].isna().all()


def test_road_aggregate_sums_bus_and_taxi(toy):
    out = metrics.add_road_aggregate(toy)
    road19 = out[(out.year == 2019) & (out["mode"] == "road")]
    assert road19["passengers_thousand"].item() == pytest.approx(1100.0)
    assert road19["income_thousand_azn"].item() == pytest.approx(700.0)


def test_recovery_index_is_100_in_base_year(toy):
    out = metrics.recovery_index(toy, "passengers_thousand", base_year=2019)
    base = out[out.year == 2019]["passengers_thousand_index"]
    assert np.allclose(base, 100.0)
    bus20 = out[(out.year == 2020) & (out["mode"] == "bus")]
    assert bus20["passengers_thousand_index"].item() == pytest.approx(50.0)


def test_mode_shares_sum_to_100(toy):
    out = metrics.mode_share(toy)
    totals = out.groupby("year")["share_pct"].sum()
    assert np.allclose(totals, 100.0)


def test_road_intensity_units(toy):
    road = metrics.add_road_aggregate(toy)
    pkm = pd.DataFrame({"year": [2019], "road_passenger_km_million": [11.0]})
    out = metrics.road_intensity(road, pkm)
    # 11 million pkm over 1.1 million passengers -> 10 km
    assert out["avg_trip_km"].item() == pytest.approx(10.0)
    # 700 thousand AZN over 11 million pkm
    assert out["azn_per_pkm"].item() == pytest.approx(700.0 / 11_000.0)


def test_road_intensity_drops_years_without_pkm(toy):
    road = metrics.add_road_aggregate(toy)
    pkm = pd.DataFrame({"year": [2019], "road_passenger_km_million": [11.0]})
    assert metrics.road_intensity(road, pkm)["year"].tolist() == [2019]


def test_decomposition_terms_sum_to_revenue_change(toy):
    enriched = metrics.add_yield(toy)
    dec = analysis.revenue_decomposition(enriched, 2019, 2020)
    recomposed = dec["volume_effect"] + dec["price_effect"] + dec["interaction"]
    assert np.allclose(recomposed, dec["revenue_change"])


def test_decomposition_rejects_missing_year(toy):
    with pytest.raises(ValueError):
        analysis.revenue_decomposition(metrics.add_yield(toy), 2019, 1999)


def test_first_differences_drop_covid_years():
    years = list(range(2019, 2026))
    rows = [
        {"year": y, "mode": m,
         "passengers_thousand": 1000.0 + 10 * i,
         "income_thousand_azn": 500.0 + 5 * i}
        for m in ["bus", "metro"] for i, y in enumerate(years)
    ]
    facts = metrics.add_yield(pd.DataFrame(rows))
    diffs = analysis.build_first_differences(facts)
    assert not diffs["year"].isin([2020, 2021]).any()
    assert not diffs["prev_year"].isin([2020, 2021]).any()
    assert set(diffs["year"]) == {2023, 2024, 2025}


def test_first_differences_exclude_sea():
    years = [2022, 2023, 2024]
    rows = [
        {"year": y, "mode": m, "passengers_thousand": 100.0 + i, "income_thousand_azn": 50.0 + i}
        for m in ["bus", "sea"] for i, y in enumerate(years)
    ]
    diffs = analysis.build_first_differences(metrics.add_yield(pd.DataFrame(rows)))
    assert "sea" not in set(diffs["mode"])


def test_regression_returns_none_when_too_few_points():
    diffs = pd.DataFrame({"d_log_q": [0.1, 0.2], "d_log_p": [0.1, 0.2], "year": [2023, 2024]})
    assert analysis.demand_regression(diffs) is None
