"""End-to-end pipeline: load -> validate -> database -> metrics -> figures -> report.

Run with:  python -m src.pipeline
"""

from __future__ import annotations

import json
import logging

import pandas as pd

from . import analysis, load, metrics, plots
from .config import BASE_YEAR, PROCESSED, FIGURES
from .database import create_schema, get_engine, query

logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(name)-14s %(message)s")
log = logging.getLogger("pipeline")


def build() -> dict:
    engine = get_engine()

    # 1. schema
    create_schema(engine)

    # 2. load and validate
    frames = load.read_raw()
    facts = load.load_database(engine, frames)

    # 3. prove the views agree with the Python layer
    sql_yield = query(engine, "SELECT year, mode, azn_per_passenger FROM v_yield")

    # 4. derived metrics
    cpi_idx = metrics.cpi_index(frames["cpi"])
    enriched = metrics.add_yield(facts)
    enriched = metrics.add_real_yield(enriched, cpi_idx)
    with_road = metrics.add_yield(metrics.add_road_aggregate(facts))

    idx = metrics.recovery_index(enriched, "passengers_thousand", BASE_YEAR)
    shares = metrics.mode_share(enriched)
    road = metrics.road_intensity(with_road, frames["road_passenger_km"])

    last_year = int(facts["year"].max())
    dec = analysis.revenue_decomposition(with_road, BASE_YEAR, last_year)
    diffs = analysis.build_first_differences(metrics.add_yield(facts))
    model = analysis.demand_regression(diffs)
    reg = analysis.regression_summary(model)

    # 5. figures
    plots.plot_recovery(idx)
    plots.plot_decomposition(dec, BASE_YEAR, last_year)
    plots.plot_yield(enriched)
    plots.plot_real_vs_nominal(enriched, "bus")
    plots.plot_road_intensity(road)

    # 6. processed outputs
    PROCESSED.mkdir(parents=True, exist_ok=True)
    enriched.to_csv(PROCESSED / "facts_enriched.csv", index=False)
    idx.to_csv(PROCESSED / "recovery_index.csv", index=False)
    shares.to_csv(PROCESSED / "mode_share.csv", index=False)
    dec.to_csv(PROCESSED / "revenue_decomposition.csv", index=False)
    road.to_csv(PROCESSED / "road_intensity.csv", index=False)

    results = {
        "years": [int(facts["year"].min()), last_year],
        "n_fact_rows": int(len(facts)),
        "sql_matches_python": bool(
            len(sql_yield) == len(enriched)
            and float((sql_yield.sort_values(["year", "mode"])["azn_per_passenger"].to_numpy()
                       - enriched.sort_values(["year", "mode"])["azn_per_passenger"].to_numpy()).max()) < 1e-9
        ),
        "total_passengers_2019_m": float(
            facts[facts.year == BASE_YEAR]["passengers_thousand"].sum() / 1000),
        "total_passengers_last_m": float(
            facts[facts.year == last_year]["passengers_thousand"].sum() / 1000),
        "trough_year": int(
            facts.groupby("year")["passengers_thousand"].sum().idxmin()),
        "decomposition": dec.to_dict(orient="records"),
        "regression": reg,
    }
    (PROCESSED / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    log.info("pipeline finished: %d figures in %s", len(list(FIGURES.glob('*.png'))), FIGURES)
    return results


def _print_headlines(r: dict) -> None:
    pd.set_option("display.width", 120)
    print("\n" + "=" * 68)
    print(f"Years covered        : {r['years'][0]}-{r['years'][1]}  ({r['n_fact_rows']} mode-year rows)")
    print(f"SQL views == Python  : {r['sql_matches_python']}")
    print(f"Passengers {r['years'][0]}        : {r['total_passengers_2019_m']:,.1f} million")
    print(f"Passengers {r['years'][1]}        : {r['total_passengers_last_m']:,.1f} million")
    print(f"Pandemic trough      : {r['trough_year']}")
    if r["regression"]:
        g = r["regression"]
        print(f"Demand regression    : slope {g['coef']:+.2f} "
              f"[{g['ci_low']:+.2f}, {g['ci_high']:+.2f}] 95% CI, n={g['n']}, p={g['p_value']:.3f}")
    print("=" * 68 + "\n")


if __name__ == "__main__":
    _print_headlines(build())
