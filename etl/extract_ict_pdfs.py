"""
Extract monthly tourist arrivals by country and entry point from the ICT's
(Instituto Costarricense de Turismo) statistical yearbooks and monthly reports.

The source PDFs publish one table per entry point ("todas las vías", "vía aérea",
SJO airport, LIR airport, land border, sea) with countries in rows and months in
columns. Numbers use a space as thousands separator ("2 919 483"), so the text
layout cannot be split naively: words are read with their x coordinates,
glued back into numbers, and assigned to the month whose header is closest.

Output: data/interim/arrivals_raw.csv  (one row per year/month/table/zone/country)
"""
from __future__ import annotations

import csv
import re
import sys
import unicodedata
from pathlib import Path

import pdfplumber

MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "setiembre", "octubre", "noviembre", "diciembre"]

# Table titles -> table code. Titles are matched by keywords and not by exact text,
# because their wording changes between years and words can come out of order.
def classify_title(text: str):
    t = norm(text)
    if "LLEGADAS" not in t or "ZONAS Y PAISES" not in t or "POR MES" not in t:
        return None
    if re.search(r"20\d\d ?- ?20\d\d|VARIACION|PUERTOS Y VIAS", t):
        return None
    for code, kw in (("AIR", "AEREA"), ("SJO", "JUAN SANTAMARIA"), ("LIR", "DANIEL ODUBER"),
                     ("LAND", "TERRESTRE"), ("SEA", "MARITIMA"), ("ALL", "TODAS LAS VIAS")):
        if kw in t:
            return code
    return None


# Titles of other tables: when one appears, the current table has ended.
STOP_PATTERN = re.compile(r"VARIACIONES PORCENTUALES|POR PUERTOS Y V[IÍ]AS|SALIDAS|Y VARIACIONES|"
                          r"POR MES, 20\d\d-20\d\d|POR MES\. 20\d\d-20\d\d|LLEGADAS INTERNACIONALES VS")

ZONES = {"TOTAL", "AMERICA DEL NORTE", "AMERICA CENTRAL", "AMERICA DEL SUR", "CARIBE",
         "EUROPA", "ASIA Y EL PACIFICO", "ASIA", "OCEANIA", "AFRICA", "ORIENTE MEDIO", "NO ESPECIFICADO",
         "NO ESPECIFICADOS"}

NUM_GAP = 4.0      # max horizontal gap (pt) between pieces of one number ("2 919 483")


def norm(text: str) -> str:
    """Upper-case, accent-free key used to compare labels across years."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"(?<=[A-Za-z])\d+$", "", text.strip())   # footnote marks: "Puerto Rico1"
    return re.sub(r"\s+", " ", text).upper().strip(" .*")


def group_rows(words, tol=2.5):
    """Group words into text lines by their vertical position."""
    rows = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if rows and abs(rows[-1][0] - w["top"]) <= tol:
            rows[-1][1].append(w)
        else:
            rows.append([w["top"], [w]])
    return [sorted(r[1], key=lambda w: w["x0"]) for r in rows]


def find_header(rows):
    """Return {column_name: x_right} for the month header row, or None."""
    for row in rows:
        names = [norm(w["text"]) for w in row]
        hits = [i for i, n in enumerate(names) if n.lower() in MONTHS]
        if len(hits) >= 6:
            cols = {names[i].lower(): row[i]["x1"] for i in hits}
            return cols, row[0]["top"]
    return None


def split_row(row):
    """Split a line into its label (leading words) and its numeric words."""
    for i, w in enumerate(row):
        if re.fullmatch(r"[\d,]+", w["text"]):
            return " ".join(x["text"] for x in row[:i]).strip(), row[i:]
    return " ".join(x["text"] for x in row).strip(), []


def numbers_in(words):
    """Glue digit pieces that sit close together into numbers: [(value, x_right)]."""
    out, cur = [], None
    for w in words:
        t = w["text"].replace(",", "")
        if not re.fullmatch(r"\d+", t):
            if cur:
                out.append(cur); cur = None
            continue
        if cur and w["x0"] - cur[2] <= NUM_GAP:
            cur = (cur[0] + t, cur[1], w["x1"])
        else:
            if cur:
                out.append(cur)
            cur = (t, w["x0"], w["x1"])
    if cur:
        out.append(cur)
    return [(int(v), x1) for v, _, x1 in out]


def extract(pdf_path: Path, year: int):
    """Walk every text line of the PDF in reading order. A table title switches the
    current table, another title ends it, a month header row sets the column positions,
    and every other line with numbers becomes data for the current table."""
    records, table, header, zone = [], None, None, None
    recent = []                     # last lines, because a title can span several lines
    pending = None                  # label-only line waiting for its numbers
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            rows = group_rows(page.extract_words(x_tolerance=1.5, keep_blank_chars=False))
            for row in rows:
                line = " ".join(w["text"] for w in row)
                recent = (recent + [line])[-3:]
                code = classify_title(" ".join(recent))
                if code:
                    table, header, zone, recent = code, None, None, []
                    continue
                if STOP_PATTERN.search(line) or re.fullmatch(r"CUADRO \d+", norm(line)):
                    # any other table (or a new "CUADRO n") ends the current one
                    table, header = None, None
                    continue
                if not table:
                    continue
                hdr = find_header([row])
                if hdr:
                    header = hdr[0]
                    continue
                if not header:
                    continue
                month_x = [(m, header[m]) for m in MONTHS if m in header]
                last_month_x = max(x for _, x in month_x)
                label, num_words = split_row(row)
                top = row[0]["top"]
                # A label and its numbers can land on two text lines when the label carries a
                # superscript ("Puerto Rico¹"): join a label-only line with a numbers-only line.
                if label and not num_words:
                    pending = (label, top)
                    continue
                if not label and num_words and pending and abs(top - pending[1]) <= 6:
                    label = pending[0]
                pending = None
                key = norm(label)
                if not key or key in ("PAISES Y/O ZONAS", "PAISES Y/O", "ZONAS", "ZONAS / PAISES", "MES") \
                        or key.startswith(("FUENTE", "NOTA", "1/", "VOLVER", "CUADRO", "LLEGADAS")):
                    continue
                nums = numbers_in(num_words)
                if not nums:
                    continue
                is_zone = key in ZONES
                if is_zone:
                    zone = key
                values, annual = {}, None
                for v, x in nums:
                    if x > last_month_x + 15:          # the year-to-date column
                        annual = v
                        continue
                    m = min(month_x, key=lambda mx: abs(mx[1] - x))
                    if abs(m[1] - x) <= 22:
                        values[m[0]] = v
                for i, m in enumerate(MONTHS, start=1):
                    if m in values:
                        records.append(dict(year=year, month=i, table=table,
                                            level="zone" if is_zone else "country",
                                            zone=key if is_zone else zone,
                                            label=label, key=key, arrivals=values[m],
                                            row_total=annual))
    return records


def main(raw_dir: Path, out_csv: Path):
    files = sorted(raw_dir.glob("*.pdf"))
    by_year = {}
    for f in files:
        y = int(re.search(r"(20\d\d)", f.name).group(1))
        # monthly report for 2025 replaces the 2025 yearbook (which has no country-by-month tables)
        if "anuario_2025" in f.name:
            continue
        by_year[y] = f
    rows = []
    for y, f in sorted(by_year.items()):
        recs = extract(f, y)
        tables = sorted({r["table"] for r in recs})
        print(f"{f.name}: {len(recs):>6} values, tables {tables}")
        rows.extend(recs)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"wrote {len(rows)} rows -> {out_csv}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
