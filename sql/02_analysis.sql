-- =====================================================================
--  Costa Rica Tourism Analytics | 02_analysis.sql
--  Business questions answered with SQL (SQLite 3.35+: CTEs and window functions).
--  2026 data covers January-October only, so full-year comparisons stop at 2025.
-- =====================================================================

-- Q1. Annual arrivals, year-over-year change and recovery vs. 2019 (pre-pandemic peak)
WITH yearly AS (
    SELECT d.year, SUM(f.arrivals) AS arrivals, COUNT(DISTINCT d.month) AS months
    FROM fact_arrivals f JOIN dim_date d USING (date_id)
    GROUP BY d.year
)
SELECT year, months, arrivals,
       ROUND(100.0 * (arrivals - LAG(arrivals) OVER (ORDER BY year))
             / LAG(arrivals) OVER (ORDER BY year), 1)                           AS yoy_pct,
       ROUND(100.0 * arrivals / (SELECT arrivals FROM yearly WHERE year = 2019), 1) AS pct_of_2019
FROM yearly
ORDER BY year;

-- Q2. 2026 year-to-date vs. the same months of 2025 and 2019
WITH ytd AS (
    SELECT d.year, SUM(f.arrivals) AS arrivals
    FROM fact_arrivals f JOIN dim_date d USING (date_id)
    WHERE d.month <= (SELECT MAX(month) FROM dim_date WHERE year = 2026)
      AND d.year IN (2019, 2025, 2026)
    GROUP BY d.year
)
SELECT year, arrivals,
       ROUND(100.0 * arrivals / (SELECT arrivals FROM ytd WHERE year = 2025) - 100, 1) AS vs_2025_pct,
       ROUND(100.0 * arrivals / (SELECT arrivals FROM ytd WHERE year = 2019) - 100, 1) AS vs_2019_pct
FROM ytd ORDER BY year;

-- Q3. Top 10 source markets in 2025, their share and change vs. 2019
WITH m AS (
    SELECT c.country_es, c.region_es,
           SUM(CASE WHEN d.year = 2025 THEN f.arrivals ELSE 0 END) AS y2025,
           SUM(CASE WHEN d.year = 2019 THEN f.arrivals ELSE 0 END) AS y2019
    FROM fact_arrivals f
    JOIN dim_date d USING (date_id) JOIN dim_country c USING (country_id)
    WHERE c.is_residual_group = 0
    GROUP BY c.country_id
)
SELECT RANK() OVER (ORDER BY y2025 DESC) AS rank_2025, country_es, region_es, y2025,
       ROUND(100.0 * y2025 / SUM(y2025) OVER (), 1)   AS share_2025_pct,
       ROUND(100.0 * (y2025 - y2019) / y2019, 1)      AS vs_2019_pct
FROM m
ORDER BY y2025 DESC
LIMIT 10;

-- Q4. Region mix: how the share of each region changed (2019 vs. 2025)
WITH r AS (
    SELECT c.region_es, c.region_sort, d.year, SUM(f.arrivals) AS arrivals
    FROM fact_arrivals f JOIN dim_date d USING (date_id) JOIN dim_country c USING (country_id)
    WHERE d.year IN (2019, 2025)
    GROUP BY c.region_es, c.region_sort, d.year
)
SELECT region_es,
       ROUND(100.0 * SUM(CASE WHEN year = 2019 THEN arrivals END)
             / (SELECT SUM(arrivals) FROM r WHERE year = 2019), 1) AS share_2019_pct,
       ROUND(100.0 * SUM(CASE WHEN year = 2025 THEN arrivals END)
             / (SELECT SUM(arrivals) FROM r WHERE year = 2025), 1) AS share_2025_pct
FROM r
GROUP BY region_es, region_sort
ORDER BY region_sort;

-- Q5. Entry points: the rise of Guanacaste's Daniel Oduber airport (LIR)
SELECT d.year,
       SUM(f.arrivals) AS total,
       ROUND(100.0 * SUM(CASE WHEN e.entry_point_code = 'SJO'  THEN f.arrivals END) / SUM(f.arrivals), 1) AS sjo_pct,
       ROUND(100.0 * SUM(CASE WHEN e.entry_point_code = 'LIR'  THEN f.arrivals END) / SUM(f.arrivals), 1) AS lir_pct,
       ROUND(100.0 * SUM(CASE WHEN e.entry_point_code = 'LAND' THEN f.arrivals END) / SUM(f.arrivals), 1) AS land_pct
FROM fact_arrivals f JOIN dim_date d USING (date_id) JOIN dim_entry_point e USING (entry_point_id)
GROUP BY d.year
ORDER BY d.year;

-- Q6. Seasonality index by month (average month = 100), stable years only
WITH monthly AS (
    SELECT d.year, d.month, d.month_name, SUM(f.arrivals) AS arrivals
    FROM fact_arrivals f JOIN dim_date d USING (date_id)
    WHERE d.year IN (2017, 2018, 2019, 2023, 2024, 2025)
    GROUP BY d.year, d.month
), idx AS (
    SELECT month, month_name,
           100.0 * arrivals / AVG(arrivals) OVER (PARTITION BY year) AS idx
    FROM monthly
)
SELECT month, month_name, ROUND(AVG(idx), 0) AS seasonality_index
FROM idx GROUP BY month, month_name ORDER BY month;

-- Q7. Which markets drive the high season? Share of each market's arrivals in Dec-Apr (2025)
SELECT c.country_es,
       SUM(f.arrivals) AS arrivals_2025,
       ROUND(100.0 * SUM(CASE WHEN d.season = 'Temporada alta' THEN f.arrivals END) / SUM(f.arrivals), 1)
           AS high_season_pct
FROM fact_arrivals f JOIN dim_date d USING (date_id) JOIN dim_country c USING (country_id)
WHERE d.year = 2025 AND c.is_residual_group = 0
GROUP BY c.country_id
HAVING SUM(f.arrivals) >= 20000
ORDER BY high_season_pct DESC;

-- Q8. Recovery speed: first month each top market got back to its 2019 level for that month
WITH m AS (
    SELECT c.country_es, d.year, d.month, SUM(f.arrivals) AS arrivals
    FROM fact_arrivals f JOIN dim_date d USING (date_id) JOIN dim_country c USING (country_id)
    WHERE c.country_key IN ('ESTADOS UNIDOS', 'CANADA', 'NICARAGUA', 'ALEMANIA', 'FRANCIA',
                            'REINO UNIDO', 'ESPANA', 'MEXICO', 'PANAMA', 'COLOMBIA')
    GROUP BY c.country_es, d.year, d.month
), cmp AS (
    SELECT a.country_es, a.year, a.month, a.arrivals, b.arrivals AS base_2019
    FROM m a JOIN m b ON b.country_es = a.country_es AND b.year = 2019 AND b.month = a.month
    WHERE a.year >= 2021
)
SELECT country_es, MIN(year * 100 + month) AS first_month_at_2019_level
FROM cmp WHERE arrivals >= base_2019
GROUP BY country_es
ORDER BY first_month_at_2019_level;
