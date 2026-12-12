# Costa Rica Tourism Analytics: from government PDFs to a Power BI dashboard

End-to-end data project on **international tourist arrivals to Costa Rica, January 2017 to October 2026**. The official numbers are only published as PDF reports by the Costa Rican Tourism Board (ICT). This project extracts them with Python, validates every value against the totals printed in the reports, models them as a star schema in SQL, and serves them to a three-page Power BI dashboard.

**Stack:** Python (pdfplumber, pandas, matplotlib, pytest) · SQL (SQLite) · Power Query (M) · DAX · Power BI

![Power BI dashboard: summary page](docs/images/dashboard_resumen.png)

## Key findings

- **Air travel is past its pre-pandemic peak, total arrivals are not.** In 2025, 2.69 M tourists arrived by air, 11% more than in 2019. Total arrivals (2.94 M) are still at 94% of 2019, because land-border arrivals fell from 709 k to 246 k and never recovered.
- **The market shifted towards North America.** Its share of arrivals went from 53% (2019) to 68% (2025): the United States grew 22% and Canada 17%. Over the same period, Central America's share fell from 22% to 8%, and arrivals from Nicaragua dropped 76%.
- **Guanacaste keeps gaining weight.** Daniel Oduber airport (LIR) handled 19% of arrivals in 2019 and 33% in January-October 2026.
- **2026 is growing again.** January-October 2026 is up 4.5% on the same months of 2025, but still 4.4% below the same months of 2019.
- **Strong seasonality.** March is the peak month (index 132, where an average month = 100) and September is the low point (58). Canadians are the most seasonal market: 68% of their 2025 arrivals fell in the December-April high season.
- **Europe came back unevenly.** The United Kingdom and Germany were back at 2019 levels by spring 2022. Spain (-17%) and France (-7%) were still below 2019 in 2025.

Charts made with Python (`analysis/make_charts.py`):

![Air vs land arrivals](docs/images/air_vs_land.png)

| Guanacaste's airport share | Top markets, 2025 vs 2019 |
|---|---|
| ![LIR share](docs/images/lir_share.png) | ![Top markets](docs/images/top_markets.png) |

## Pipeline

```mermaid
flowchart LR
    A["ICT PDFs<br/>yearbooks 2017-2024<br/>monthly reports 2025-2026"] --> B["extract_ict_pdfs.py<br/>tables → long format"]
    B --> C{"validate_extraction.py<br/>47,841 values checked"}
    C -->|pass| D["transform.py<br/>star schema + derived entry points"]
    C -->|fail| X["pipeline stops"]
    D --> E[("SQLite warehouse")]
    D --> F["CSV model"]
    E --> G["02_analysis.sql<br/>business questions"]
    F --> H["Power BI<br/>Power Query + DAX"]
```

Run everything with one command:

```bash
pip install -r requirements.txt
python run_pipeline.py      # PDFs -> validated CSV -> star schema -> SQLite -> charts
pytest -q                   # unit tests for the parsing helpers
```

## The extraction problem

The ICT tables look simple, but they are hard to read by machine:

- **Thousands separated by spaces.** "2 919 483" comes out as three separate words. The extractor uses the x coordinates of every word to glue the pieces back together, then assigns each number to the closest month header.
- **Formats change every year.** Titles are worded differently, the 2017 yearbook splits Asia and Oceania into separate regions, and the 2025-2026 reports write country names in upper case. Titles are matched by keywords, and countries by a normalized key with no accents or footnote marks.
- **Layout quirks.** Superscript footnotes ("Puerto Rico¹", "VÍA AÉREA¹") split a line in two or put words out of order. A table can continue on the next page without repeating its title.
- **Missing tables.** The 2025 yearbook has no country-by-month tables, so 2025 comes from the December monthly report. The 2025-2026 reports also have no sea-arrivals table.

## Data quality

Nothing reaches the model unless it reconciles with the source:

| Check | Result |
|---|---|
| Each row's 12 months add up to the year-to-date total printed in the PDF | ✅ all rows |
| The countries of each region add up to the region row, every month | ✅ all regions |
| The regions add up to the TOTAL row, every month | ✅ all months |
| No row read twice | ✅ |
| All entry points = air + land + sea, for every year | ✅ difference 0 |
| Derived sea arrivals (all − air − land) match the published sea table, 2017-2024 | ✅ 6,652 of 6,652 rows |
| Annual totals match the ICT yearbooks (e.g. 2025 = 2,943,991) | ✅ |

## Data model

```mermaid
erDiagram
    fact_arrivals }o--|| dim_date : date_id
    fact_arrivals }o--|| dim_country : country_id
    fact_arrivals }o--|| dim_entry_point : entry_point_id
    fact_arrivals { int date_id FK
        int country_id FK
        int entry_point_id FK
        int arrivals }
    dim_date { int date_id PK "yyyymm"
        int month_index "consecutive, for rolling windows"
        date date
        string season "high Dec-Apr / green May-Nov"
        string period "pre-pandemic / pandemic / recovery" }
    dim_country { int country_id PK
        string country_es
        string country_en
        string iso3 "for map visuals"
        string region_es }
    dim_entry_point { int entry_point_id PK
        string entry_point_code "SJO, LIR, OTHER_AIR, LAND, SEA"
        string mode }
```

**Grain:** month × country of residence × entry point (27,496 rows, 24.9 M arrivals). Entry points are built so that they always add up to the official total. `OTHER_AIR` (Tobías Bolaños and Limón airports) is air minus SJO minus LIR, and `SEA` is all minus air minus land. Both derivations are verified against the published tables where those exist.

## Power BI dashboard

The report is saved as a Power BI project (`.pbip`): the semantic model is in TMDL and the report in PBIR, so every table, relationship, DAX measure and visual is a readable text file under version control. A PDF export is in [`docs/costa_rica_tourism_dashboard.pdf`](docs/costa_rica_tourism_dashboard.pdf).

| Page | What it answers |
|---|---|
| **Resumen** | How many tourists arrived, how that compares with the previous year and with 2019, and how air, land and sea arrivals moved month by month. |
| **Mercados** | Which countries the tourists come from, the top 10 markets, and how far each region has recovered against the same months of 2019. |
| **Temporada y puntos de entrada** | Which months are high and low season, how the weight of each airport and border changed, and which markets travel most in the December-April high season. |

| Markets | Season and entry points |
|---|---|
| ![Markets page](docs/images/dashboard_mercados.png) | ![Season page](docs/images/dashboard_temporada.png) |

**Model:** one fact table (`fact_arrivals`) and three dimensions (`dim_date`, `dim_country`, `dim_entry_point`), loaded from the CSVs in `data/processed/` through Power Query with a `DataFolder` parameter. A `_Measures` table holds 14 DAX measures: year-over-year on matching months, recovery against the same months of 2019, a rolling 12-month total, region and market shares, the LIR share, the high-season share and a seasonality index. The date table is monthly, so the measures use `month_index` instead of the daily time-intelligence functions.

**Checked against the source:** with the year slicer on 2025 the cards show 2,943,991 arrivals, +0.8% year over year, 93.8% of 2019 and a 30.7% LIR share, the same values the SQL queries and the ICT yearbook give.

### Open it

1. Install [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop) (Windows, free).
2. Clone the repository and open `powerbi/costa_rica_tourism.pbip`.
3. Go to **Transform data → Edit parameters** and set `DataFolder` to the full path of your `data/processed/` folder, ending in `\`.
4. Click **Refresh**.

Other files in `powerbi/`: `power_query.m` and `measures.dax` (the same M and DAX as plain text), `theme.json` (report theme) and `GUIA_POWER_BI.md` (step-by-step guide in Spanish to rebuild the report by hand).

## Repository structure

```
data/
  raw/            ICT PDFs (source)
  interim/        arrivals_raw.csv: every value as read from the PDFs
  processed/      star schema as CSV (Power BI source)
  warehouse/      cr_tourism.db (SQLite)
etl/              extract, validate, transform, load
sql/              01_schema.sql, 02_analysis.sql (8 business questions)
analysis/         make_charts.py
powerbi/          Power BI project (.pbip), Power Query, DAX, theme, build guide
tests/            pytest unit tests
docs/images/      charts and dashboard screenshots
docs/             dashboard PDF export
```

## Source

Instituto Costarricense de Turismo (ICT), *Anuario Estadístico de Turismo* 2017-2024, and the monthly international arrivals reports for December 2025 and October 2026, compiled from Dirección General de Migración y Extranjería records. Data available at [ict.go.cr](https://www.ict.go.cr/en/statistics/statistical-reports.html).

## Author

José Daniel Alvarado Reyes · Information Systems Engineering, Universidad Internacional de las Américas (Costa Rica).
