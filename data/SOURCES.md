# Data sources

All figures are official statistics published by the **State Statistical Committee
of the Republic of Azerbaijan** (stat.gov.az). No private, internal or proprietary
data is used in this project.

| File | Source | Table | Coverage |
|---|---|---|---|
| `raw/passengers.csv` | *Transport in Azerbaijan* statistical yearbooks, [2024 edition](https://www.stat.gov.az/menu/6/statistical_yearbooks/source/transport_2024.pdf) and [2026 edition](https://www.stat.gov.az/menu/6/statistical_yearbooks/source/transport_2026.pdf) | Table 3, *Passenger transportation in the transport sector* | 2019–2025 |
| `raw/income.csv` | same yearbooks | Table 4.4, *Income from passenger transportation* | 2019–2025 |
| `raw/published_totals.csv` | same yearbooks | totals row of Tables 3 and 4.4 | 2019–2025 |
| `raw/road_passenger_km.csv` | *Transport in Azerbaijan 2026* | Table 30.8, republic-wide road passenger turnover | 2021–2025 |
| `raw/cpi.csv` | World Bank / IMF annual consumer price inflation for Azerbaijan (series `FPCPITOTLZGAZE`) | — | 2020–2024 |

## Units

- `passengers_thousand` — thousand passengers carried.
- `income_thousand_azn` — thousand Azerbaijani manats, **current prices of each year**.
- `road_passenger_km_million` — million passenger-kilometres.
- `cpi_inflation_pct` — annual average consumer price inflation, percent.

## Modes

Only leaf modes are stored: `railway`, `sea`, `air`, `metro`, `bus`, `taxi`.
Two aggregates are derived rather than stored, which lets the pipeline check itself:

- `road = bus + taxi`
- `total = railway + sea + air + metro + road`

`raw/published_totals.csv` holds the totals exactly as printed in the yearbooks.
`tests/test_data_integrity.py` re-adds the leaf modes and asserts that both
identities reproduce the published totals for every year. They do, to the manat
and to the thousand passengers, which is the main evidence that the figures were
transcribed correctly.

## Known limitations

- **Annual only.** The yearbooks publish these tables annually. Seven years is a
  short series; see the methodology section of the README for what that rules out.
- **CPI stops at 2024.** The World Bank annual series had no 2025 observation when
  this dataset was compiled, so real-price figures are reported for 2020–2024 only
  and the real-terms chart simply ends there. Nothing is extrapolated to fill it.
- **Income is operator revenue, not fares paid.** It is revenue earned from carrying
  passengers, which includes subsidised and contracted services. "Implied average
  revenue per passenger" is therefore a revenue-yield measure, not an observed ticket
  price. The README is explicit about this.
- **Sea transport is tiny** (18–28 thousand passengers a year) and its revenue is
  volatile, so its derived yield swings wildly. It is kept in the data for
  completeness and excluded from the elasticity work.
