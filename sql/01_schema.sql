-- =====================================================================
--  Costa Rica Tourism Analytics | 01_schema.sql
--  Star schema for international tourist arrivals (SQLite; portable to
--  SQL Server / PostgreSQL with minor type changes).
--  Grain of the fact table: month x country of residence x entry point.
-- =====================================================================

DROP VIEW  IF EXISTS vw_arrivals;
DROP TABLE IF EXISTS fact_arrivals;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_country;
DROP TABLE IF EXISTS dim_entry_point;

CREATE TABLE dim_date (
    date_id      INTEGER PRIMARY KEY,          -- yyyymm
    month_index  INTEGER NOT NULL UNIQUE,      -- 1, 2, 3... consecutive months (rolling windows)
    date         DATE    NOT NULL,             -- first day of the month
    year         INTEGER NOT NULL,
    month        INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name   TEXT    NOT NULL,
    month_short  TEXT    NOT NULL,
    quarter      TEXT    NOT NULL,
    season       TEXT    NOT NULL,             -- Temporada alta (Dec-Apr) / verde (May-Nov)
    period       TEXT    NOT NULL              -- Pre-pandemia / Pandemia / Recuperación
);

CREATE TABLE dim_country (
    country_id         INTEGER PRIMARY KEY,
    country_key        TEXT    NOT NULL UNIQUE,  -- normalized name used to match across years
    country_es         TEXT    NOT NULL,
    country_en         TEXT    NOT NULL,
    iso3               TEXT,                     -- NULL for residual groups ("Otros Europa")
    is_residual_group  INTEGER NOT NULL CHECK (is_residual_group IN (0, 1)),
    region_es          TEXT    NOT NULL,
    region_en          TEXT    NOT NULL,
    region_sort        INTEGER NOT NULL
);

CREATE TABLE dim_entry_point (
    entry_point_id    INTEGER PRIMARY KEY,
    entry_point_code  TEXT    NOT NULL UNIQUE,   -- SJO, LIR, OTHER_AIR, LAND, SEA
    entry_point_name  TEXT    NOT NULL,
    mode              TEXT    NOT NULL,          -- Aérea / Terrestre / Marítima
    province          TEXT    NOT NULL,
    sort_order        INTEGER NOT NULL
);

CREATE TABLE fact_arrivals (
    date_id         INTEGER NOT NULL REFERENCES dim_date (date_id),
    country_id      INTEGER NOT NULL REFERENCES dim_country (country_id),
    entry_point_id  INTEGER NOT NULL REFERENCES dim_entry_point (entry_point_id),
    arrivals        INTEGER NOT NULL CHECK (arrivals > 0),
    PRIMARY KEY (date_id, country_id, entry_point_id)
);

CREATE INDEX ix_fact_country ON fact_arrivals (country_id);
CREATE INDEX ix_fact_entry   ON fact_arrivals (entry_point_id);

-- Flat view for ad-hoc analysis
CREATE VIEW vw_arrivals AS
SELECT d.date, d.year, d.month, d.month_name, d.season, d.period,
       c.country_es, c.country_en, c.iso3, c.region_es, c.region_en,
       e.entry_point_code, e.entry_point_name, e.mode,
       f.arrivals
FROM fact_arrivals f
JOIN dim_date        d ON d.date_id        = f.date_id
JOIN dim_country     c ON c.country_id     = f.country_id
JOIN dim_entry_point e ON e.entry_point_id = f.entry_point_id;
