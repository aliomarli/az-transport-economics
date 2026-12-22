# Azerbaijan Passenger Transport: Volume vs Fare Analysis

Where does transport revenue growth actually come from: more passengers, or higher fares per passenger?
Built on official statistics for six transport modes, 2019-2025.

[![tests](https://github.com/aliomarli/az-transport-economics/actions/workflows/tests.yml/badge.svg)](https://github.com/aliomarli/az-transport-economics/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat&logo=postgresql&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat&logo=sqlite&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=flat&logo=pandas&logoColor=white)
![statsmodels](https://img.shields.io/badge/statsmodels-4051B5?style=flat)
![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C?style=flat)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat&logo=pytest&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat)

---

## Dataset

**Passenger transport statistics** from the State Statistical Committee of Azerbaijan
- **42 rows**: 6 modes x 7 years (2019-2025)
- **Measures:** passengers carried, operator revenue, road passenger-kilometres
- **Modes:** bus, metro, taxi, air, railway, sea
- **Extra:** annual CPI inflation, for constant-price figures

No internal or proprietary data. Every figure is downloadable from stat.gov.az.

---

## Pipeline Overview

```
Raw CSVs (5 files)
   │
   ▼
Validation  ──►  re-add modes, reconcile against published totals
   │  • road = bus + taxi
   │  • total = railway + sea + air + metro + road
   │  • pipeline refuses to run if any year is off by >0.5 units
   ▼
SQL database (SQLite by default, PostgreSQL via DATABASE_URL)
   │  • dim_mode / fact_passenger_year / published_totals / cpi
   │  • CHECK constraints on negative values
   ▼
Derived metrics (SQL views + Python, cross-checked to 1e-9)
   ├── revenue yield  = income / passengers
   ├── CPI index      = chained inflation, 2020 = 100
   ├── recovery index = passengers indexed to 2019 = 100
   └── road intensity = trip length, revenue per passenger-km
   ▼
Analysis
   │  • Volume / price decomposition of revenue change
   │  • Pooled first-difference regression, year fixed effects
   ▼
5 figures + results.json + processed CSVs
```

---

## Results

### What drove the revenue change, 2019 → 2025

| Mode | Revenue change | Volume effect | Fare-yield effect | Verdict |
|---|---:|---:|---:|---|
| **Bus** | +373 m AZN | +51 m | **+298 m** | fare-driven |
| **Air** | +219 m AZN | **+549 m** | −215 m | volume-driven |
| Taxi | +111 m AZN | +64 m | +36 m | mixed |
| Metro | +48 m AZN | −3 m | **+53 m** | fare-driven, ridership fell |
| Railway | +0.1 m AZN | +28 m | −10 m | flat |

Four fifths of the bus revenue increase came from higher revenue per passenger, not from
carrying more people. The metro carried **fewer** passengers in 2025 than in 2019 and still
earned 69% more. Air is the mirror image.

### Recovery from 2020, indexed to 2019 = 100

| Mode | 2020 | 2025 |
|---|---:|---:|
| Railway | 55 | **267** |
| Air | 21 | 154 |
| Taxi | 63 | 131 |
| Bus | 61 | 108 |
| Metro | 32 | **96** |

Total passengers fell 42.7% in 2020 (2,057 → 1,178 million) and reached 2,215 million by 2025.
Metro is the only mode still below its pre-pandemic level.

### Nominal vs real bus fare

| | 2019 | 2025 | Change |
|---|---:|---:|---|
| Revenue per passenger, current prices | 0.37 AZN | 0.54 AZN | **+46%** |
| Revenue per passenger, 2020 prices | 0.39 (2020) | 0.40 (2024) | **+4.5%** |

Inflation absorbed almost the entire nominal increase. In real terms the bus fare has been
falling since 2021.

### Demand regression

Pooled first differences, year fixed effects, pandemic years excluded, HC1 standard errors.

| Metric | Value |
|---|---|
| Observations | 15 |
| Coefficient on Δlog(revenue per passenger) | −0.25 |
| 95% confidence interval | [−0.57, +0.07] |
| p-value | 0.129 |

The sign matches demand theory. The interval includes zero, so **this is not an elasticity
estimate and is not quoted as one.** Reasons are in [Limitations](#limitations).

---

## Figures

![Passengers indexed to 2019](reports/figures/fig1_recovery_index.png)

![Revenue decomposition](reports/figures/fig2_revenue_decomposition.png)

![Revenue yield by mode](reports/figures/fig3_revenue_yield.png)

![Bus yield, current vs constant prices](reports/figures/fig4_real_vs_nominal.png)

![Road trip length and revenue per passenger-km](reports/figures/fig5_road_intensity.png)

---

## Method

Revenue is yield times volume, so a change in `R = P·Q` splits exactly into three terms:

```
ΔR = P₀·(Q₁−Q₀)        volume effect
   + Q₀·(P₁−P₀)        fare-yield effect
   + (P₁−P₀)·(Q₁−Q₀)   interaction
```

The three sum to the observed revenue change. `tests/test_metrics.py` asserts it.

---

## Data Validation

The yearbooks print per-mode figures **and** a total. Only the per-mode figures go into the
fact table. The totals are kept separately and used as an independent check:

```
INFO    src.load       totals check passed for 7 years
INFO    src.load       loaded 42 fact rows across 7 years
```

All seven years reconcile exactly, for both passengers and revenue. Tests also confirm the
check **fails** when a figure is corrupted, so it is a real test and not a tautology.

Derived quantities are defined once, in the SQL views. `tests/test_pipeline.py` asserts the
Python layer reproduces them to within 1e-9, so querying the database by hand gives the same
numbers as the pipeline.

---

## Limitations

Stated up front, because they decide what this dataset can and cannot answer.

- **Seven annual observations.** No seasonality, no time-series cross-validation, no ML model
  worth the name. No forecast is published, because a forecast from seven points would be a
  line with false confidence intervals around it.
- **Fares are regulated.** They move with costs and policy, not demand, so the regressor is
  not exogenous. A causal elasticity would need monthly route-level data and a tariff change
  to use as variation.
- **Income is operator revenue, not ticket prices.** It includes subsidised and contracted
  services. "Revenue per passenger" is a yield, not an observed fare.
- **CPI series ends in 2024.** Constant-price figures stop there. Nothing is extrapolated.
- **Sea transport is tiny** (18-28 thousand passengers a year) and its yield swings wildly.
  Kept in the data, excluded from the regression.

---

## Tech Stack

- **Database:** SQLite (default, no server) or PostgreSQL, via SQLAlchemy, same portable schema
- **Data processing:** pandas, NumPy, SQL views
- **Statistics:** statsmodels (OLS with robust standard errors)
- **Visualisation:** matplotlib, contrast-validated categorical palette
- **Testing:** pytest, 27 tests, run on Python 3.10 and 3.12 in CI

---

## Getting Started

```bash
git clone https://github.com/aliomarli/az-transport-economics.git
cd az-transport-economics
pip install -r requirements.txt

pytest -q                 # 27 tests
python -m src.pipeline    # rebuilds everything in a few seconds
```

Writes 5 PNGs to `reports/figures/`, processed tables and `results.json` to `data/processed/`.

To run against PostgreSQL instead of SQLite:

```bash
export DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/az_transport
python -m src.pipeline
```

---

## Project Structure

```
├── .github/workflows/    # CI: tests + full pipeline on every push
├── data/
│   ├── raw/              # 5 source CSVs
│   ├── processed/        # generated tables + results.json
│   └── SOURCES.md        # table-by-table provenance and units
├── sql/
│   ├── 01_schema.sql     # star schema, CHECK constraints
│   └── 02_analysis_views.sql
├── src/
│   ├── config.py         # paths, database URL, mode metadata
│   ├── database.py       # engine, schema execution, query helper
│   ├── load.py           # read → validate → load
│   ├── metrics.py        # price index, yield, recovery, road intensity
│   ├── analysis.py       # decomposition, first differences, regression
│   ├── plots.py          # 5 figures
│   └── pipeline.py       # entry point
├── tests/                # 27 tests
├── notebooks/            # exploration over the same modules
└── reports/figures/      # generated PNGs
```

---

## Key Takeaways

- Revenue growth and ridership growth are **different stories**, and conflating them hides
  what is actually happening to a transport network.
- A fare rise of 46% in cash terms was worth 4.5% after inflation. Nominal tariff figures
  mislead without a deflator.
- Reconciling against independently published totals catches transcription errors that no
  amount of modelling will.
- Small data deserves honest methods. The decomposition is exact; the regression is reported
  with its confidence interval and labelled inconclusive.

---

## Data Sources

State Statistical Committee of the Republic of Azerbaijan, *Transport in Azerbaijan*
statistical yearbooks, [2024](https://www.stat.gov.az/menu/6/statistical_yearbooks/source/transport_2024.pdf)
and [2026](https://www.stat.gov.az/menu/6/statistical_yearbooks/source/transport_2026.pdf) editions.
CPI from the World Bank annual series for Azerbaijan.

Full provenance per file: [`data/SOURCES.md`](data/SOURCES.md).

---

## Author

**Ali Omarli**
Business and Data Analyst, Baku

LinkedIn: [linkedin.com/in/ali-omarli](https://www.linkedin.com/in/ali-omarli/)
Email: [alikomarov10@gmail.com](mailto:alikomarov10@gmail.com)

I work on exactly this question day to day, whether a revenue line is moving because of
ridership or because of tariffs. That work uses data I cannot publish, so this repository
runs the same method on figures anyone can download and check.

---

## Licence

MIT. See [LICENSE](LICENSE). The underlying statistics are published by the State Statistical
Committee of the Republic of Azerbaijan and should be cited as such.
