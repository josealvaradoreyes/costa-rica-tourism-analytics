"""Static preview charts for the README, read straight from the SQLite warehouse."""
import sqlite3
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

DB, OUT = Path(sys.argv[1]), Path(sys.argv[2])
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": GRID,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False})
con = sqlite3.connect(DB)


def style(ax, title, subtitle):
    ax.set_title(title, loc="left", fontsize=14, fontweight="bold", color=TEXT, pad=26)
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, color=MUTED, fontsize=10)
    ax.grid(axis="y", color=GRID, linewidth=0.8); ax.set_axisbelow(True)


# 1. Air vs land arrivals by year (full years only)
df = pd.read_sql("""SELECT d.year, e.mode, SUM(f.arrivals) a FROM fact_arrivals f
    JOIN dim_date d USING(date_id) JOIN dim_entry_point e USING(entry_point_id)
    WHERE d.year <= 2025 GROUP BY 1,2""", con).pivot(index="year", columns="mode", values="a") / 1e6
fig, ax = plt.subplots(figsize=(10, 5.2))
for col, color in (("Aérea", BLUE), ("Terrestre", ORANGE)):
    ax.plot(df.index, df[col], color=color, linewidth=2, marker="o", markersize=6)
    ax.annotate(f"{'Air' if col == 'Aérea' else 'Land'}  {df[col].iloc[-1]:.2f} M", (df.index[-1], df[col].iloc[-1]),
                xytext=(8, 0), textcoords="offset points", va="center", color=TEXT, fontsize=10)
ax.axvspan(2019.75, 2021.75, color="#f2f2f2", zorder=0)
ax.text(2020.75, df.values.max() * 0.97, "COVID-19", ha="center", color=MUTED, fontsize=9)
ax.set_xlim(2016.6, 2026.2); ax.set_ylim(0, None); ax.set_ylabel("Arrivals (millions)")
ax.set_xticks(df.index)
style(ax, "Air arrivals beat 2019; land arrivals never came back",
      "International tourist arrivals to Costa Rica by mode of entry, 2017-2025")
fig.text(0.01, 0.01, "Source: ICT with data from DGME · extracted from the ICT statistical yearbooks", color=MUTED, fontsize=8)
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT / "air_vs_land.png", dpi=150); plt.close(fig)

# 2. Share of arrivals through LIR (Guanacaste)
df = pd.read_sql("""SELECT d.year, 100.0*SUM(CASE WHEN e.entry_point_code='LIR' THEN f.arrivals END)/SUM(f.arrivals) lir
    FROM fact_arrivals f JOIN dim_date d USING(date_id) JOIN dim_entry_point e USING(entry_point_id)
    GROUP BY 1""", con)
fig, ax = plt.subplots(figsize=(10, 4.6))
ax.bar(df.year.astype(str), df.lir, color=AQUA, width=0.6)
for x, y in zip(df.year.astype(str), df.lir):
    ax.text(x, y + 0.6, f"{y:.0f}%", ha="center", color=TEXT, fontsize=10)
ax.set_ylim(0, 40); ax.set_ylabel("% of all arrivals")
style(ax, "Guanacaste's airport went from 1 in 5 to 1 in 3 arrivals",
      "Share of international arrivals entering through Daniel Oduber airport (LIR) · 2026 = Jan-Oct")
fig.text(0.01, 0.01, "Source: ICT with data from DGME", color=MUTED, fontsize=8)
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT / "lir_share.png", dpi=150); plt.close(fig)

# 3. Top markets 2025 vs 2019
df = pd.read_sql("""SELECT c.country_en, SUM(CASE WHEN d.year=2025 THEN f.arrivals END) y25,
    SUM(CASE WHEN d.year=2019 THEN f.arrivals END) y19
    FROM fact_arrivals f JOIN dim_date d USING(date_id) JOIN dim_country c USING(country_id)
    WHERE c.is_residual_group=0 GROUP BY 1 ORDER BY y25 DESC LIMIT 10""", con)
df["chg"] = 100 * (df.y25 - df.y19) / df.y19
df = df.iloc[::-1]
fig, ax = plt.subplots(figsize=(10, 5.4))
colors = [BLUE if v >= 0 else ORANGE for v in df.chg]
ax.barh(df.country_en, df.chg, color=colors, height=0.6)
for y, (v, n) in enumerate(zip(df.chg, df.y25)):
    ax.text(v + (1.5 if v >= 0 else -1.5), y, f"{v:+.0f}%  ({n/1000:,.0f}k in 2025)", va="center",
            ha="left" if v >= 0 else "right", color=TEXT, fontsize=9.5)
ax.axvline(0, color=MUTED, linewidth=1); ax.set_xlim(-115, 60)
ax.set_xlabel("Change in arrivals, 2025 vs 2019")
ax.grid(axis="x", color=GRID, linewidth=0.8); ax.set_axisbelow(True)
ax.set_title("North America grew; Central American markets shrank", loc="left", fontsize=14,
             fontweight="bold", color=TEXT, pad=26)
ax.text(0, 1.02, "Top 10 source markets of 2025 and their change since the pre-pandemic year",
        transform=ax.transAxes, color=MUTED, fontsize=10)
fig.text(0.01, 0.01, "Source: ICT with data from DGME", color=MUTED, fontsize=8)
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(OUT / "top_markets.png", dpi=150); plt.close(fig)
print("charts written to", OUT)
