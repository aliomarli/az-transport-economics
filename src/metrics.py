"""Derived series: price index, revenue yield, recovery indices, road intensity."""

from __future__ import annotations

import pandas as pd

from .config import BASE_YEAR, CPI_BASE_YEAR


def cpi_index(cpi: pd.DataFrame, base_year: int = CPI_BASE_YEAR) -> pd.DataFrame:
    """Chain annual inflation rates into a price index with ``base_year`` = 100.

    ``cpi_inflation_pct`` for year *y* is the price change during *y*, so the
    index starts at 100 in the first available year and compounds forward.
    """
    cpi = cpi.sort_values("year").reset_index(drop=True)
    if base_year not in set(cpi["year"]):
        raise ValueError(f"CPI base year {base_year} is not in the CPI data")

    index, level = [], 100.0
    for _, row in cpi.iterrows():
        if row["year"] == base_year:
            level = 100.0
        else:
            level *= 1.0 + row["cpi_inflation_pct"] / 100.0
        index.append(level)

    out = cpi.copy()
    out["cpi_index"] = index
    return out[["year", "cpi_inflation_pct", "cpi_index"]]


def add_yield(facts: pd.DataFrame) -> pd.DataFrame:
    """Add implied average revenue per passenger, in manats.

    Income is in thousand AZN and passengers in thousands, so the ratio is
    already AZN per passenger.
    """
    out = facts.copy()
    out["azn_per_passenger"] = out["income_thousand_azn"] / out["passengers_thousand"]
    return out


def add_real_yield(facts: pd.DataFrame, cpi_idx: pd.DataFrame) -> pd.DataFrame:
    """Add the yield deflated to constant prices of the CPI base year.

    Years with no CPI observation keep ``NaN`` rather than being extrapolated.
    """
    out = facts.merge(cpi_idx[["year", "cpi_index"]], on="year", how="left")
    out["real_azn_per_passenger"] = out["azn_per_passenger"] / (out["cpi_index"] / 100.0)
    return out


def add_road_aggregate(facts: pd.DataFrame) -> pd.DataFrame:
    """Append a synthetic ``road`` row (bus + taxi) for each year."""
    road = (
        facts[facts["mode"].isin(["bus", "taxi"])]
        .groupby("year", as_index=False)[["passengers_thousand", "income_thousand_azn"]]
        .sum()
    )
    road["mode"] = "road"
    return pd.concat([facts, road], ignore_index=True).sort_values(["year", "mode"])


def recovery_index(facts: pd.DataFrame, column: str, base_year: int = BASE_YEAR) -> pd.DataFrame:
    """Index a column to ``base_year`` = 100 within each mode."""
    base = (
        facts[facts["year"] == base_year]
        .set_index("mode")[column]
        .rename("base_value")
    )
    out = facts.merge(base, left_on="mode", right_index=True, how="left")
    out[f"{column}_index"] = 100.0 * out[column] / out["base_value"]
    return out.drop(columns="base_value")


def mode_share(facts: pd.DataFrame, column: str = "passengers_thousand") -> pd.DataFrame:
    """Each mode's share of the yearly total, in percent (leaf modes only)."""
    leaf = facts[facts["mode"] != "road"].copy()
    totals = leaf.groupby("year")[column].transform("sum")
    leaf["share_pct"] = 100.0 * leaf[column] / totals
    return leaf[["year", "mode", column, "share_pct"]]


def road_intensity(facts: pd.DataFrame, pkm: pd.DataFrame) -> pd.DataFrame:
    """Average trip length and revenue per passenger-kilometre for road transport.

    Only years present in both the fact table and the passenger-kilometre table
    are returned, so the short pkm series does not silently become NaN rows.
    """
    road = facts[facts["mode"] == "road"][
        ["year", "passengers_thousand", "income_thousand_azn"]
    ]
    out = road.merge(pkm, on="year", how="inner")
    # pkm are millions, passengers thousands -> km per passenger
    out["avg_trip_km"] = out["road_passenger_km_million"] * 1_000.0 / out["passengers_thousand"]
    # income is thousand AZN, pkm millions -> AZN per passenger-km
    out["azn_per_pkm"] = out["income_thousand_azn"] / (out["road_passenger_km_million"] * 1_000.0)
    return out.sort_values("year").reset_index(drop=True)
