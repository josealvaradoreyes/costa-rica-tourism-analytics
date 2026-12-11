"""Create the SQLite warehouse from sql/01_schema.sql and load the processed CSVs."""
import sqlite3
import sys
from pathlib import Path

import pandas as pd


def load(processed: Path, schema_sql: Path, db_path: Path):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as con:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(schema_sql.read_text(encoding="utf-8"))
        for table in ["dim_date", "dim_country", "dim_entry_point", "fact_arrivals"]:
            df = pd.read_csv(processed / f"{table}.csv")
            df.to_sql(table, con, if_exists="append", index=False)
            print(f"{table:<16} {len(df):>7,} rows")
        orphans = con.execute("PRAGMA foreign_key_check").fetchall()
        if orphans:
            sys.exit(f"foreign key violations: {orphans[:5]}")


if __name__ == "__main__":
    load(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
