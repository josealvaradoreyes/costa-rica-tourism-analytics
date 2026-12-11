"""
Turn the validated raw extraction into a star schema ready for SQL and Power BI.

Grain of the fact table: one row per month x country of residence x entry point.

Entry points are built so that they add up exactly to the official total:
  SJO        Juan Santamaría airport               (published table)
  LIR        Daniel Oduber airport, Guanacaste     (published table)
  OTHER_AIR  Tobías Bolaños and Limón airports     = air total - SJO - LIR
  LAND       land and river borders                (published table)
  SEA        sea                                   = all - air - land
For 2017-2024 the yearbooks also publish the sea table; the derived SEA value is
checked against it so the derivation is proven before it is used for 2025-2026.

Outputs (data/processed/): dim_date.csv, dim_country.csv, dim_entry_point.csv,
fact_arrivals.csv
"""
import sys
from pathlib import Path

import pandas as pd

REGION_ALIASES = {"ASIA": "ASIA Y EL PACIFICO", "OCEANIA": "ASIA Y EL PACIFICO"}
COUNTRY_ALIASES = {"PUERTO": "PUERTO RICO", "OTROS ASIA": "OTROS ASIA Y EL PACIFICO",
                   "OTROS OCEANIA": "OTROS ASIA Y EL PACIFICO",
                   "REP. DEM. POP. DE COREA(NORTE)": "REP. DEM. POP. COREA (NORTE)"}

REGIONS = {  # key: (Spanish name, English name, sort order)
    "AMERICA DEL NORTE": ("América del Norte", "North America", 1),
    "AMERICA CENTRAL": ("América Central", "Central America", 2),
    "AMERICA DEL SUR": ("América del Sur", "South America", 3),
    "CARIBE": ("Caribe", "Caribbean", 4),
    "EUROPA": ("Europa", "Europe", 5),
    "ASIA Y EL PACIFICO": ("Asia y el Pacífico", "Asia & Pacific", 6),
    "AFRICA": ("África", "Africa", 7),
    "ORIENTE MEDIO": ("Oriente Medio", "Middle East", 8),
}

COUNTRIES = {  # key: (Spanish name, English name, ISO 3166 alpha-3 or "" for residual groups)
    "CANADA": ("Canadá", "Canada", "CAN"), "ESTADOS UNIDOS": ("Estados Unidos", "United States", "USA"),
    "MEXICO": ("México", "Mexico", "MEX"),
    "BELICE": ("Belice", "Belize", "BLZ"), "EL SALVADOR": ("El Salvador", "El Salvador", "SLV"),
    "GUATEMALA": ("Guatemala", "Guatemala", "GTM"), "HONDURAS": ("Honduras", "Honduras", "HND"),
    "NICARAGUA": ("Nicaragua", "Nicaragua", "NIC"), "PANAMA": ("Panamá", "Panama", "PAN"),
    "ARGENTINA": ("Argentina", "Argentina", "ARG"), "BOLIVIA": ("Bolivia", "Bolivia", "BOL"),
    "BRASIL": ("Brasil", "Brazil", "BRA"), "CHILE": ("Chile", "Chile", "CHL"),
    "COLOMBIA": ("Colombia", "Colombia", "COL"), "ECUADOR": ("Ecuador", "Ecuador", "ECU"),
    "GUYANA": ("Guyana", "Guyana", "GUY"), "GUYANA FRANCESA": ("Guayana Francesa", "French Guiana", "GUF"),
    "PARAGUAY": ("Paraguay", "Paraguay", "PRY"), "PERU": ("Perú", "Peru", "PER"),
    "SURINAM": ("Surinam", "Suriname", "SUR"), "URUGUAY": ("Uruguay", "Uruguay", "URY"),
    "VENEZUELA": ("Venezuela", "Venezuela", "VEN"),
    "BAHAMAS": ("Bahamas", "Bahamas", "BHS"), "BERMUDA": ("Bermudas", "Bermuda", "BMU"),
    "CUBA": ("Cuba", "Cuba", "CUB"), "HAITI": ("Haití", "Haiti", "HTI"), "JAMAICA": ("Jamaica", "Jamaica", "JAM"),
    "PUERTO RICO": ("Puerto Rico", "Puerto Rico", "PRI"),
    "REPUBLICA DOMINICANA": ("República Dominicana", "Dominican Republic", "DOM"),
    "TRINIDAD Y TOBAGO": ("Trinidad y Tobago", "Trinidad and Tobago", "TTO"),
    "OTROS CARIBE": ("Otros Caribe", "Other Caribbean", ""),
    "ALEMANIA": ("Alemania", "Germany", "DEU"), "AUSTRIA": ("Austria", "Austria", "AUT"),
    "BELGICA": ("Bélgica", "Belgium", "BEL"), "DINAMARCA": ("Dinamarca", "Denmark", "DNK"),
    "ESLOVAQUIA": ("Eslovaquia", "Slovakia", "SVK"), "ESPANA": ("España", "Spain", "ESP"),
    "FINLANDIA": ("Finlandia", "Finland", "FIN"), "FRANCIA": ("Francia", "France", "FRA"),
    "HUNGRIA": ("Hungría", "Hungary", "HUN"), "IRLANDA": ("Irlanda", "Ireland", "IRL"),
    "ISRAEL": ("Israel", "Israel", "ISR"), "ITALIA": ("Italia", "Italy", "ITA"),
    "NORUEGA": ("Noruega", "Norway", "NOR"), "PAISES BAJOS": ("Países Bajos", "Netherlands", "NLD"),
    "POLONIA": ("Polonia", "Poland", "POL"), "PORTUGAL": ("Portugal", "Portugal", "PRT"),
    "REINO UNIDO": ("Reino Unido", "United Kingdom", "GBR"),
    "REPUBLICA CHECA": ("República Checa", "Czechia", "CZE"), "RUMANIA": ("Rumania", "Romania", "ROU"),
    "RUSIA": ("Rusia", "Russia", "RUS"), "SUECIA": ("Suecia", "Sweden", "SWE"),
    "SUIZA": ("Suiza", "Switzerland", "CHE"), "OTROS EUROPA": ("Otros Europa", "Other Europe", ""),
    "CHINA": ("China", "China", "CHN"), "FILIPINAS": ("Filipinas", "Philippines", "PHL"),
    "INDIA": ("India", "India", "IND"), "JAPON": ("Japón", "Japan", "JPN"),
    "REP. DE COREA (SUR)": ("Corea del Sur", "South Korea", "KOR"),
    "REP. DEM. POP. COREA (NORTE)": ("Corea del Norte", "North Korea", "PRK"),
    "TAIWAN": ("Taiwán", "Taiwan", "TWN"), "AUSTRALIA": ("Australia", "Australia", "AUS"),
    "NUEVA ZELANDA": ("Nueva Zelanda", "New Zealand", "NZL"),
    "OTROS ASIA Y EL PACIFICO": ("Otros Asia y el Pacífico", "Other Asia & Pacific", ""),
    "MARRUECOS": ("Marruecos", "Morocco", "MAR"), "NIGERIA": ("Nigeria", "Nigeria", "NGA"),
    "SUDAFRICA": ("Sudáfrica", "South Africa", "ZAF"), "OTROS AFRICA": ("Otros África", "Other Africa", ""),
    "ARABIA SAUDITA": ("Arabia Saudita", "Saudi Arabia", "SAU"), "EGIPTO": ("Egipto", "Egypt", "EGY"),
    "EMIRATOS ARABES UNIDOS": ("Emiratos Árabes Unidos", "United Arab Emirates", "ARE"),
    "JORDANIA": ("Jordania", "Jordan", "JOR"), "LIBANO": ("Líbano", "Lebanon", "LBN"),
    "OTROS ORIENTE MEDIO": ("Otros Oriente Medio", "Other Middle East", ""),
}

ENTRY_POINTS = [  # code, name, mode, province, sort
    ("SJO", "Aeropuerto Juan Santamaría (SJO)", "Aérea", "Alajuela", 1),
    ("LIR", "Aeropuerto Daniel Oduber (LIR)", "Aérea", "Guanacaste", 2),
    ("OTHER_AIR", "Otros aeropuertos (Tobías Bolaños, Limón)", "Aérea", "San José / Limón", 3),
    ("LAND", "Fronteras terrestres y fluviales", "Terrestre", "Varias", 4),
    ("SEA", "Puertos marítimos", "Marítima", "Varias", 5),
]

MONTHS_ES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
             "Setiembre", "Octubre", "Noviembre", "Diciembre"]


def build(raw_csv: Path, out_dir: Path):
    raw = pd.read_csv(raw_csv)
    c = raw[raw.level == "country"].copy()
    c["region"] = c.zone.replace(REGION_ALIASES)
    c["country"] = c.key.replace(COUNTRY_ALIASES)
    unknown = set(c.country) - set(COUNTRIES)
    if unknown:
        sys.exit(f"Countries without a reference entry: {sorted(unknown)}")
    c = c.groupby(["year", "month", "table", "region", "country"], as_index=False).arrivals.sum()

    wide = c.pivot_table(index=["year", "month", "region", "country"], columns="table",
                         values="arrivals", aggfunc="sum", fill_value=0).reset_index()
    for col in ["ALL", "AIR", "SJO", "LIR", "LAND", "SEA"]:
        if col not in wide:
            wide[col] = 0
    wide["OTHER_AIR"] = wide.AIR - wide.SJO - wide.LIR
    wide["SEA_DERIVED"] = wide.ALL - wide.AIR - wide.LAND

    # --- proof that the derivations are exact where the sea table is published ---
    published = wide[wide.year <= 2024]
    bad_sea = published[published.SEA_DERIVED != published.SEA]
    neg = wide[(wide.OTHER_AIR < 0) | (wide.SEA_DERIVED < 0)]
    print(f"sea check (2017-2024): {len(published) - len(bad_sea):,} of {len(published):,} rows match the published sea table")
    print(f"negative derived values: {len(neg)}")
    if len(bad_sea) or len(neg):
        print(bad_sea.head(), neg.head())
        sys.exit("Derived entry points do not reconcile with the published tables")

    wide["SEA"] = wide.SEA_DERIVED
    fact = wide.melt(id_vars=["year", "month", "region", "country"],
                     value_vars=[e[0] for e in ENTRY_POINTS], var_name="entry_point", value_name="arrivals")
    fact = fact[fact.arrivals > 0]
    check = fact.groupby(["year"]).arrivals.sum().sub(wide.groupby("year").ALL.sum())
    assert (check == 0).all(), "fact table does not add up to the official totals"

    # --- dimensions ---
    out_dir.mkdir(parents=True, exist_ok=True)
    dates = wide[["year", "month"]].drop_duplicates().sort_values(["year", "month"])
    dim_date = pd.DataFrame({
        "date_id": dates.year * 100 + dates.month,
        "month_index": range(1, len(dates) + 1),          # consecutive month number, for rolling windows
        "date": pd.to_datetime(dict(year=dates.year, month=dates.month, day=1)).dt.date,
        "year": dates.year, "month": dates.month,
        "month_name": [MONTHS_ES[m - 1] for m in dates.month],
        "month_short": [MONTHS_ES[m - 1][:3] for m in dates.month],
        "quarter": "T" + ((dates.month - 1) // 3 + 1).astype(str),
        # Costa Rica's dry "high season" runs December-April; May-November is the green season
        "season": ["Temporada alta" if m in (12, 1, 2, 3, 4) else "Temporada verde" for m in dates.month],
        "period": ["Pandemia (abr 2020 - dic 2021)" if (y == 2020 and m >= 4) or y == 2021
                   else ("Pre-pandemia" if y < 2020 or (y == 2020 and m < 4) else "Recuperación")
                   for y, m in zip(dates.year, dates.month)],
    })
    dim_country = pd.DataFrame(
        [(i + 1, k, v[0], v[1], v[2] or None, int(not v[2])) for i, (k, v) in enumerate(COUNTRIES.items())],
        columns=["country_id", "country_key", "country_es", "country_en", "iso3", "is_residual_group"])
    region_of = c.drop_duplicates("country").set_index("country").region
    dim_country["region_es"] = dim_country.country_key.map(lambda k: REGIONS[region_of[k]][0])
    dim_country["region_en"] = dim_country.country_key.map(lambda k: REGIONS[region_of[k]][1])
    dim_country["region_sort"] = dim_country.country_key.map(lambda k: REGIONS[region_of[k]][2])
    dim_entry = pd.DataFrame(ENTRY_POINTS, columns=["entry_point_code", "entry_point_name", "mode",
                                                    "province", "sort_order"])
    dim_entry.insert(0, "entry_point_id", range(1, len(dim_entry) + 1))

    fact = fact.merge(dim_country[["country_id", "country_key"]], left_on="country", right_on="country_key")
    fact = fact.merge(dim_entry[["entry_point_id", "entry_point_code"]], left_on="entry_point",
                      right_on="entry_point_code")
    fact["date_id"] = fact.year * 100 + fact.month
    fact = fact[["date_id", "country_id", "entry_point_id", "arrivals"]].sort_values(
        ["date_id", "country_id", "entry_point_id"])

    dim_date.to_csv(out_dir / "dim_date.csv", index=False)
    dim_country.to_csv(out_dir / "dim_country.csv", index=False)
    dim_entry.to_csv(out_dir / "dim_entry_point.csv", index=False)
    fact.to_csv(out_dir / "fact_arrivals.csv", index=False)
    print(f"fact_arrivals: {len(fact):,} rows, {fact.arrivals.sum():,} arrivals, "
          f"{dim_date.date.min()} to {dim_date.date.max()}")


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
