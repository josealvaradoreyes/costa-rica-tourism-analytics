"""
Cross-check the extracted values against the totals printed in the PDFs.

Three checks per year and table:
  1. Row check:   sum of the 12 months of each row  == the row's year-to-date column
  2. Zone check:  sum of the countries of a zone   == the zone row, every month
  3. Total check: sum of the zones                 == the TOTAL row, every month
Plus a duplicate check (the same row read twice).
Exits with code 1 if anything fails, so the pipeline stops on bad data.
"""
import sys
import pandas as pd


def validate(df: pd.DataFrame) -> pd.DataFrame:
    problems = []
    dup = df.duplicated(["year", "month", "table", "level", "zone", "key"], keep=False)
    for _, r in df[dup].drop_duplicates(["year", "table", "key"]).iterrows():
        problems.append(("duplicate", r.year, r.table, r.key, None, None, None))

    df = df.drop_duplicates(["year", "month", "table", "level", "zone", "key"])
    rows = df.dropna(subset=["row_total"]).groupby(["year", "table", "level", "zone", "key"]).agg(
        s=("arrivals", "sum"), t=("row_total", "first")).reset_index()
    for _, r in rows[rows.s != rows.t].iterrows():
        problems.append(("row", r.year, r.table, r.key, None, r.s, r.t))

    countries = df[df.level == "country"].groupby(["year", "table", "month", "zone"]).arrivals.sum()
    zones = df[(df.level == "zone") & (df.key != "TOTAL")].set_index(["year", "table", "month", "key"]).arrivals
    zones.index.names = ["year", "table", "month", "zone"]
    cmp = pd.concat([countries.rename("countries"), zones.rename("zone_row")], axis=1).fillna(0)
    for idx, r in cmp[cmp.countries != cmp.zone_row].iterrows():
        problems.append(("zone", idx[0], idx[1], idx[3], idx[2], r.countries, r.zone_row))

    zsum = df[(df.level == "zone") & (df.key != "TOTAL")].groupby(["year", "table", "month"]).arrivals.sum()
    total = df[df.key == "TOTAL"].set_index(["year", "table", "month"]).arrivals
    cmp = pd.concat([zsum.rename("zones"), total.rename("total")], axis=1).fillna(0)
    for idx, r in cmp[cmp.zones != cmp.total].iterrows():
        problems.append(("total", idx[0], idx[1], "TOTAL", idx[2], r.zones, r.total))

    return pd.DataFrame(problems, columns=["check", "year", "table", "row", "month", "computed", "published"])


if __name__ == "__main__":
    df = pd.read_csv(sys.argv[1])
    res = validate(df)
    if res.empty:
        print(f"OK: {len(df):,} values passed row, zone, total and duplicate checks")
        sys.exit(0)
    print(res.groupby(["year", "table", "check"]).size().to_string())
    print(res.head(40).to_string())
    sys.exit(1)
