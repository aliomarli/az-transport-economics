"""Revenue decomposition and an exploratory demand regression."""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
import statsmodels.api as sm

from .config import COVID_YEARS, ELASTICITY_EXCLUDE

log = logging.getLogger(__name__)


def revenue_decomposition(facts: pd.DataFrame, start: int, end: int) -> pd.DataFrame:
    """Split each mode's revenue change into volume, price and interaction effects.

    Revenue is yield times volume, so for R = P*Q between two years:

        dR = P0*(Q1-Q0)   volume effect
           + Q0*(P1-P0)   price effect
           + (P1-P0)*(Q1-Q0)   interaction

    The three terms sum exactly to the revenue change, which the tests assert.
    """
    cols = ["mode", "passengers_thousand", "income_thousand_azn", "azn_per_passenger"]
    a = facts[facts["year"] == start][cols].set_index("mode")
    b = facts[facts["year"] == end][cols].set_index("mode")
    if a.empty or b.empty:
        raise ValueError(f"no data for {start} or {end}")

    joined = a.join(b, lsuffix="_0", rsuffix="_1", how="inner")
    q0, q1 = joined["passengers_thousand_0"], joined["passengers_thousand_1"]
    p0, p1 = joined["azn_per_passenger_0"], joined["azn_per_passenger_1"]

    out = pd.DataFrame(
        {
            "revenue_0": joined["income_thousand_azn_0"],
            "revenue_1": joined["income_thousand_azn_1"],
            "volume_effect": p0 * (q1 - q0),
            "price_effect": q0 * (p1 - p0),
            "interaction": (p1 - p0) * (q1 - q0),
        }
    )
    out["revenue_change"] = out["revenue_1"] - out["revenue_0"]
    out["pct_change"] = 100.0 * out["revenue_change"] / out["revenue_0"]
    return out.reset_index().sort_values("revenue_change", ascending=False)


def build_first_differences(facts: pd.DataFrame) -> pd.DataFrame:
    """Year-on-year log changes in passengers and yield, by mode.

    Pandemic years are dropped: any pair whose start or end year is in
    ``COVID_YEARS`` reflects lockdowns rather than pricing, and leaving them in
    would dominate every estimate.
    """
    df = facts[(facts["mode"] != "road") & (~facts["mode"].isin(ELASTICITY_EXCLUDE))].copy()
    df = df.sort_values(["mode", "year"])

    df["d_log_q"] = df.groupby("mode")["passengers_thousand"].transform(
        lambda s: np.log(s).diff()
    )
    df["d_log_p"] = df.groupby("mode")["azn_per_passenger"].transform(
        lambda s: np.log(s).diff()
    )
    df["prev_year"] = df.groupby("mode")["year"].shift(1)

    df = df.dropna(subset=["d_log_q", "d_log_p", "prev_year"])
    covid = set(COVID_YEARS)
    keep = ~(df["year"].isin(covid) | df["prev_year"].isin(covid))
    return df.loc[keep, ["year", "prev_year", "mode", "d_log_q", "d_log_p"]].reset_index(drop=True)


def demand_regression(diffs: pd.DataFrame):
    """Regress the log change in passengers on the log change in yield.

    Year dummies absorb economy-wide shocks, including general inflation, so the
    slope compares modes whose yield moved differently within the same year.

    This is an association, not a causal elasticity. Fares here are regulated or
    negotiated and move with costs and policy, and the sample is tiny. The README
    says so; the number is reported with its confidence interval for that reason.
    Returns ``None`` when there are too few observations to fit.
    """
    if len(diffs) < 8:
        log.warning("only %d observations: skipping regression", len(diffs))
        return None

    X = pd.get_dummies(diffs[["d_log_p", "year"]], columns=["year"], drop_first=True, dtype=float)
    X = sm.add_constant(X)
    model = sm.OLS(diffs["d_log_q"].astype(float), X).fit(cov_type="HC1")
    log.info("regression fitted on %d observations", int(model.nobs))
    return model


def regression_summary(model) -> dict | None:
    """Pull the headline slope, its robust confidence interval and fit."""
    if model is None:
        return None
    ci = model.conf_int().loc["d_log_p"]
    return {
        "n": int(model.nobs),
        "coef": float(model.params["d_log_p"]),
        "std_err": float(model.bse["d_log_p"]),
        "p_value": float(model.pvalues["d_log_p"]),
        "ci_low": float(ci.iloc[0]),
        "ci_high": float(ci.iloc[1]),
        "r_squared": float(model.rsquared),
    }
