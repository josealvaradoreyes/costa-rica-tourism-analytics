"""Run the whole pipeline: PDFs -> validated raw values -> star schema -> SQLite -> charts.

    python run_pipeline.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
STEPS = [
    ["etl/extract_ict_pdfs.py", "data/raw", "data/interim/arrivals_raw.csv"],
    ["etl/validate_extraction.py", "data/interim/arrivals_raw.csv"],
    ["etl/transform.py", "data/interim/arrivals_raw.csv", "data/processed"],
    ["etl/load_sqlite.py", "data/processed", "sql/01_schema.sql", "data/warehouse/cr_tourism.db"],
    ["analysis/make_charts.py", "data/warehouse/cr_tourism.db", "docs/images"],
]

for step in STEPS:
    print(f"\n>>> {step[0]}")
    result = subprocess.run([sys.executable, *step], cwd=ROOT)
    if result.returncode != 0:
        sys.exit(f"Pipeline stopped: {step[0]} failed")
print("\nPipeline finished.")
