"""Unit tests for the parsing helpers of the PDF extractor."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "etl"))
from extract_ict_pdfs import classify_title, norm, numbers_in, split_row  # noqa: E402
from validate_extraction import validate  # noqa: E402


def w(text, x0, x1):
    return {"text": text, "x0": x0, "x1": x1, "top": 100.0}


def test_norm_removes_accents_and_footnote_marks():
    assert norm("  Puerto Rico1 ") == "PUERTO RICO"
    assert norm("ASIA Y EL PACÍFICO") == "ASIA Y EL PACIFICO"
    assert norm("República   Dominicana") == "REPUBLICA DOMINICANA"


def test_numbers_with_space_thousands_separator_are_glued():
    # "2 919 483" is printed as three words 2.2pt apart; the next column starts 10pt later
    words = [w("2", 690.0, 695.0), w("919", 697.2, 711.0), w("483", 713.2, 727.0), w("306", 740.0, 754.0)]
    assert numbers_in(words) == [(2919483, 727.0), (306, 754.0)]


def test_split_row_separates_label_from_values():
    row = [w("Trinidad", 60, 90), w("y", 92, 96), w("Tobago", 98, 125), w("55", 200, 210), w("68", 240, 250)]
    label, nums = split_row(row)
    assert label == "Trinidad y Tobago"
    assert [x["text"] for x in nums] == ["55", "68"]


def test_classify_title_handles_wording_changes():
    assert classify_title("LLEGADAS INTERNACIONALES A COSTA RICA, TODAS LAS VÍAS, SEGÚN ZONAS Y PAÍSES, POR MES. 2017") == "ALL"
    # 2025 air title mentions the airports by name: it must still be the air total, not SJO
    assert classify_title("LLEGADAS INTERNACIONALES DE TURISTAS VÍA AÉREA (Aeropuertos Juan Santamaría, "
                          "Daniel Oduber Q, Tobías Bolaños y Limón), SEGÚN ZONAS Y PAÍSES POR MES 2025") == "AIR"
    # words out of order because of a superscript footnote mark
    assert classify_title("AÉREA1, LLEGADAS INTERNACIONALES A COSTA RICA, VÍA SEGÚN ZONAS Y PAÍSES POR MES, 2023") == "AIR"
    assert classify_title("LLEGADAS INTERNACIONALES A COSTA RICA, AEROPUERTO INTERNACIONAL JUAN SANTAMARÍA (SJO), "
                          "SEGÚN ZONAS Y PAÍSES POR MES, 2024") == "SJO"
    # multi-year and variation tables are not monthly country tables
    assert classify_title("LLEGADAS INTERNACIONALES A COSTA RICA Y VARIACIONES, TODAS LAS VÍAS SEGÚN ZONAS Y PAÍSES, 2020-2024") is None


def _table(zone_value):
    rows = [dict(year=2024, month=1, table="ALL", level="zone", zone="TOTAL", key="TOTAL", arrivals=30, row_total=30),
            dict(year=2024, month=1, table="ALL", level="zone", zone="CARIBE", key="CARIBE", arrivals=zone_value, row_total=zone_value),
            dict(year=2024, month=1, table="ALL", level="country", zone="CARIBE", key="CUBA", arrivals=10, row_total=10),
            dict(year=2024, month=1, table="ALL", level="country", zone="CARIBE", key="JAMAICA", arrivals=20, row_total=20)]
    return pd.DataFrame(rows)


def test_validation_passes_consistent_table():
    assert validate(_table(30)).empty


def test_validation_flags_zone_that_does_not_add_up():
    problems = validate(_table(31))
    assert {"zone", "total"} <= set(problems.check)
