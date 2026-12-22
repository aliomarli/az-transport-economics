-- Analysis views. Every derived quantity is defined once, here, so the Python
-- layer and anyone querying the database by hand get identical numbers.

-- Road is an aggregate of bus and taxi, not a stored mode.
CREATE VIEW v_road_aggregate AS
SELECT f.year,
       'road' AS mode,
       SUM(f.passengers_thousand) AS passengers_thousand,
       SUM(f.income_thousand_azn) AS income_thousand_azn
FROM fact_passenger_year f
JOIN dim_mode d ON d.mode = f.mode
WHERE d.is_road = 1
GROUP BY f.year;

-- Implied average revenue per passenger, in manats.
-- This is a revenue yield, not an observed ticket price: see README.
CREATE VIEW v_yield AS
SELECT f.year,
       f.mode,
       f.passengers_thousand,
       f.income_thousand_azn,
       f.income_thousand_azn / f.passengers_thousand AS azn_per_passenger
FROM fact_passenger_year f
WHERE f.passengers_thousand > 0;

-- Each mode's share of all passengers carried in that year, in percent.
CREATE VIEW v_mode_share AS
SELECT f.year,
       f.mode,
       100.0 * f.passengers_thousand / t.total_passengers AS share_pct
FROM fact_passenger_year f
JOIN (
    SELECT year, SUM(passengers_thousand) AS total_passengers
    FROM fact_passenger_year
    GROUP BY year
) t ON t.year = f.year;
