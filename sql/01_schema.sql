-- Azerbaijan transport sector: star-shaped schema.
-- Portable SQL: runs unchanged on SQLite and PostgreSQL.

DROP VIEW IF EXISTS v_yield;
DROP VIEW IF EXISTS v_mode_share;
DROP VIEW IF EXISTS v_road_aggregate;
DROP TABLE IF EXISTS fact_passenger_year;
DROP TABLE IF EXISTS published_totals;
DROP TABLE IF EXISTS road_passenger_km;
DROP TABLE IF EXISTS cpi;
DROP TABLE IF EXISTS dim_mode;

CREATE TABLE dim_mode (
    mode        TEXT PRIMARY KEY,
    label       TEXT    NOT NULL,
    is_road     INTEGER NOT NULL DEFAULT 0,  -- 1 if the mode rolls up into "road"
    is_urban    INTEGER NOT NULL DEFAULT 0   -- 1 for predominantly urban services
);

-- One row per mode per year. Grain is enforced by the primary key.
CREATE TABLE fact_passenger_year (
    year                 INTEGER NOT NULL,
    mode                 TEXT    NOT NULL REFERENCES dim_mode(mode),
    passengers_thousand  REAL    NOT NULL CHECK (passengers_thousand >= 0),
    income_thousand_azn  REAL    NOT NULL CHECK (income_thousand_azn >= 0),
    PRIMARY KEY (year, mode)
);

-- Totals exactly as printed in the yearbooks, kept to validate the fact table.
CREATE TABLE published_totals (
    year                 INTEGER PRIMARY KEY,
    passengers_thousand  REAL NOT NULL,
    income_thousand_azn  REAL NOT NULL
);

CREATE TABLE road_passenger_km (
    year                       INTEGER PRIMARY KEY,
    road_passenger_km_million  REAL NOT NULL
);

CREATE TABLE cpi (
    year               INTEGER PRIMARY KEY,
    cpi_inflation_pct  REAL NOT NULL
);
