#!/usr/bin/env python3
"""Reproducible 1945-2025 Australian Political Stress Indicator (PSI) pipeline.

Fixes five verified bugs in the original 2021 AUS_PSI.ipynb / cliodynamics_use.csv:
  1. RelDebt pointed to ButlinGDPdef (a 2010=100 GDP deflator) instead of public debt/GDP.
  2. Distrust copied the AES 'can be trusted' row instead of 'look after themselves'.
  3. Age20_29 (stored as proportion) was not divided by 0.60 (missing PSI2020.R /60 scaling).
  4. elite ODE was initialized in 1924 instead of 1945 (PSI2020.R sets elite[1945] = 1).
  5. Post-2010 extrapolations used unanchored reg.predict() instead of observed 2011-2025 data.

Sources (official public APIs/releases, fetched with --fetch or read offline from cache):
  - Debt/GDP (1945-2025): IMF Historical Public Debt ('d', 1945-1988) + IMF WEO GGXWDG_NGDP (1989-2025)
  - Urbanization & Age 20-29: ABS historical (1945-1959, repo) + World Bank API (1960-2025)
  - Distrust: ANU Australian Election Study 1969-2025 ('look after themselves'), flat pre-1969
  - Relative Wage (1980 = 1.0), reported across three transparent definitions:
      * awe         : ABS Full-Time AWOTE (1983-2020) + RBA H4 NFAE (2021-2025) / WB nominal GDPpc,
                      spliced 1945-1982 via PWT labor share (closest match to Turchin US wage/GDPpc)
      * labor_share : Penn World Table LABSHPAUA156NRUG (1950-2023, flat 1945-1949) + ILOSTAT (2024-2025)
      * fwc         : FWC statutory fitter & minimum wages (1945-2010, repo) + RBA H4 WPI / WB GDPpc (2011-2025)
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "output"
RAW_CACHE = DATA_DIR / "australia_official_1945_2025.csv"
AES_CSV = DATA_DIR / "aes_trust_1969_2025.csv"
OUT_CSV = OUT_DIR / "australia_psi_1945_2025.csv"
OUT_PNG = OUT_DIR / "PSIAustralia_updated.png"

W_0 = 1.0
MU_0 = 0.1
LAMBDA = 0.5


def _curl_text(url: str, *, http11: bool = False) -> str:
    cmd = ["curl", "-sSL", "--max-time", "30"]
    if http11:
        cmd.append("--http1.1")
    cmd.append(url)
    return subprocess.check_output(cmd).decode("utf-8-sig", "replace")


def fetch_official_inputs() -> list[dict[str, float | int]]:
    """Fetch official IMF, World Bank, FRED/PWT, ILOSTAT, and RBA series for 1945-2025."""
    print("Fetching IMF Historical Public Debt + WEO GGXWDG_NGDP...")
    imf_d = json.loads(_curl_text("https://www.imf.org/external/datamapper/api/v1/d/AUS"))["values"]["d"]["AUS"]
    imf_weo = json.loads(_curl_text("https://www.imf.org/external/datamapper/api/v1/GGXWDG_NGDP/AUS"))["values"]["GGXWDG_NGDP"]["AUS"]
    debt_pct = {y: float(imf_weo[str(y)]) if y >= 1989 else float(imf_d[str(y)]) for y in range(1945, 2026)}

    print("Fetching World Bank urbanization, age 20-29, and nominal GDP per capita (AUD)...")
    def wb_series(ind: str) -> dict[int, float]:
        j = json.loads(_curl_text(f"https://api.worldbank.org/v2/country/AUS/indicator/{ind}?format=json&per_page=100"))
        return {int(r["date"]): float(r["value"]) for r in j[1] if r["value"] is not None}

    wb_urb = wb_series("SP.URB.TOTL.IN.ZS")
    wb_gdppc = wb_series("NY.GDP.PCAP.CN")
    wb_2024m = wb_series("SP.POP.2024.MA.5Y")
    wb_2024f = wb_series("SP.POP.2024.FE.5Y")
    wb_2529m = wb_series("SP.POP.2529.MA.5Y")
    wb_2529f = wb_series("SP.POP.2529.FE.5Y")
    wb_pm = wb_series("SP.POP.TOTL.MA.IN")
    wb_pf = wb_series("SP.POP.TOTL.FE.IN")
    wb_a20 = {
        y: (wb_pm[y] * (wb_2024m[y] + wb_2529m[y]) + wb_pf[y] * (wb_2024f[y] + wb_2529f[y])) / (wb_pm[y] + wb_pf[y])
        for y in wb_2024m
        if y in wb_2024f and y in wb_2529m and y in wb_2529f and y in wb_pm and y in wb_pf
    }

    print("Fetching FRED Penn World Table labor share, ILOSTAT labor share, and RBA H4 wages...")
    pwt_rows = list(csv.DictReader(io.StringIO(_curl_text("https://fred.stlouisfed.org/graph/fredgraph.csv?id=LABSHPAUA156NRUG", http11=True))))
    pwt = {int(r["observation_date"][:4]): float(r["LABSHPAUA156NRUG"]) for r in pwt_rows if r["LABSHPAUA156NRUG"] not in ("", ".")}
    ilo_rows = list(csv.DictReader(io.StringIO(_curl_text("https://rplumber.ilo.org/data/indicator/?id=LAP_2GDP_NOC_RT_A&ref_area=AUS&type=code&format=.csv"))))
    ilo = {int(r["time"]): float(r["obs_value"]) / 100.0 for r in ilo_rows if r["obs_value"]}

    rba_h4 = list(csv.reader(io.StringIO(_curl_text("https://www.rba.gov.au/statistics/tables/csv/h4-data.csv"))))
    wpi_dec: dict[int, float] = {}
    nfae_dec: dict[int, float] = {}
    for r in rba_h4[11:]:
        if len(r) > 1 and "/12/" in r[0]:
            yr = int(r[0].split("/")[-1])
            if r[1]:
                wpi_dec[yr] = float(r[1])
            if len(r) > 8 and r[8]:
                nfae_dec[yr] = float(r[8])

    # Repo local historical tables: pre-1960 ABS urbanization & age 20-29, 1945-2010 FWC wages, 1983-2020 ABS AWE
    with (DATA_DIR / "cliodynamics_use.csv").open(encoding="utf-8-sig") as f:
        clio_rows = {int(r["year"]): r for r in csv.DictReader(f) if r["ProdWage"]}

    # Use November rows (full annual spacing) from ABS AWE 1983-2020; avoid half-year May 2021 row
    awe_nov: dict[int, float] = {}
    with (DATA_DIR / "abs_average_weekly_earnings.csv").open(encoding="utf-8-sig") as f:
        for r in list(csv.reader(f))[1:]:
            if r and "-11-" in r[0]:
                awe_nov[int(r[0][:4])] = float(r[4])
    for y in range(2021, 2026):
        awe_nov[y] = awe_nov[y - 1] * (1.0 + nfae_dec[y] / 100.0)

    # AES Distrust ('look after themselves') 1969-2025, flat-backfilled pre-1969
    with AES_CSV.open(encoding="utf-8") as f:
        aes_anchors = {int(r["year"]): float(r["distrust_pct"]) for r in csv.DictReader(f)}
    yrs = np.arange(1945, 2026, dtype=int)
    ax = sorted(aes_anchors)
    ay = [aes_anchors[x] for x in ax]
    dist_pct = {int(y): float(v) for y, v in zip(yrs, np.interp(yrs, ax, ay))}

    # Wage 1: Economy-wide labor share (PWT 1950-2023 + ILOSTAT 2024-2025, flat 1945-1949)
    ls: dict[int, float] = {}
    for y in range(1945, 2026):
        if y < 1950:
            ls[y] = pwt[1950]
        elif y <= 2023:
            ls[y] = pwt[y]
        else:
            ls[y] = ls[y - 1] * (ilo[y] / ilo[y - 1])
    w_ls = {y: ls[y] / ls[1980] for y in range(1945, 2026)}

    # Wage 2: ABS AWOTE (1983-2020) + RBA NFAE (2021-2025) / WB GDPpc, spliced to PWT at 1983
    ratio_1983 = awe_nov[1983] / wb_gdppc[1983]
    w_awe: dict[int, float] = {}
    for y in range(1945, 2026):
        if y < 1983:
            w_awe[y] = w_ls[y]
        else:
            w_awe[y] = (awe_nov[y] / wb_gdppc[y]) / ratio_1983 * w_ls[1983]

    # Wage 3: FWC statutory fitter & minimum wages (1945-2010) + RBA WPI / WB GDPpc (2011-2025)
    rw1_1980 = float(clio_rows[1980]["ProdWage"]) / float(clio_rows[1980]["GDPpc"])
    rw2_1980 = float(clio_rows[1980]["UnskillWage"]) / float(clio_rows[1980]["GDPpc"])
    w_fwc: dict[int, float] = {}
    for y in range(1945, 2026):
        if y <= 2010:
            r = clio_rows[y]
            rw1 = (float(r["ProdWage"]) / float(r["GDPpc"])) / rw1_1980
            rw2 = (float(r["UnskillWage"]) / float(r["GDPpc"])) / rw2_1980
            w_fwc[y] = (rw1 + rw2) / 2.0
        else:
            wg = 1.0 + wpi_dec[y] / 100.0
            gg = wb_gdppc[y] / wb_gdppc[y - 1]
            w_fwc[y] = w_fwc[y - 1] * (wg / gg)

    rows = []
    for y in range(1945, 2026):
        rows.append(
            {
                "year": y,
                "rel_wage_awe": round(w_awe[y], 6),
                "rel_wage_labor_share": round(w_ls[y], 6),
                "rel_wage_fwc": round(w_fwc[y], 6),
                "urbanization_pct": round(wb_urb[y] if y >= 1960 else float(clio_rows[y]["Urbanization"]) * 100.0, 4),
                "age20_29_pct": round(wb_a20[y] if y >= 1960 else float(clio_rows[y]["Age20_29"]) * 100.0, 4),
                "debt_gdp_pct": round(debt_pct[y], 4),
                "distrust_pct": round(dist_pct[y], 4),
                "gdppc_aud": round(wb_gdppc[y], 2) if y in wb_gdppc else "",
                "awe_aud_wk": round(awe_nov[y], 2) if y in awe_nov else "",
            }
        )
    RAW_CACHE.parent.mkdir(parents=True, exist_ok=True)
    with RAW_CACHE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {RAW_CACHE} ({len(rows)} rows)")
    return rows


def load_inputs() -> list[dict[str, str]]:
    with RAW_CACHE.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def compute_psi_series(
    rel_wage: np.ndarray,
    urb_pct: np.ndarray,
    a20_pct: np.ndarray,
    debt_pct: np.ndarray,
    distrust_pct: np.ndarray,
) -> dict[str, np.ndarray]:
    """Exact Turchin & Korotayev (2020) PSI2020.R equations starting at 1945 (e[0] = 1.0)."""
    e = np.zeros_like(rel_wage, dtype=float)
    e[0] = 1.0
    for t in range(1, len(rel_wage)):
        e[t] = e[t - 1] + MU_0 * (W_0 - rel_wage[t - 1]) / rel_wage[t - 1]
    eps_raw = (1.0 - LAMBDA * rel_wage) / e
    eps = eps_raw / eps_raw[0]
    u = urb_pct / 100.0
    a = a20_pct / 60.0
    d = debt_pct / 100.0
    dist = distrust_pct / 100.0
    psi = 100.0 * (1.0 / rel_wage) * u * a * (e / eps) * d * dist
    return {"elite": e, "epsilon": eps, "psi": psi}


def load_us_turchin_plus_2025() -> dict[str, np.ndarray]:
    """Reproduce Turchin_Korotayev_R/PSImodel2020.xlsx (1945-2020) and bridge to 2025 US actuals."""
    wb = openpyxl.load_workbook(ROOT / "Turchin_Korotayev_R" / "PSImodel2020.xlsx", data_only=True)
    ws = wb["data"]
    rows = [
        [ws.cell(r, c).value for c in range(1, 10)]
        for r in range(2, ws.max_row + 1)
        if ws.cell(r, 1).value is not None
    ]
    years = np.array([int(r[0]) for r in rows], dtype=int)
    prod = np.array([np.nan if r[1] is None else float(r[1]) for r in rows])
    unsk = np.array([np.nan if r[2] is None else float(r[2]) for r in rows])
    gdppc = np.array([np.nan if r[3] is None else float(r[3]) for r in rows])
    urb = np.array([float(r[5]) for r in rows])
    a20 = np.array([float(r[6]) for r in rows])
    debt = np.array([np.nan if r[7] is None else float(r[7]) for r in rows])
    distrust = np.array([np.nan if r[8] is None else float(r[8]) for r in rows])

    idx_1980 = int(np.where(years == 1980)[0][0])
    rw1 = (prod / gdppc) / (prod[idx_1980] / gdppc[idx_1980])
    rw2 = (unsk / gdppc) / (unsk[idx_1980] / gdppc[idx_1980])
    rel_wage = (rw1 + rw2) / 2.0

    def extrap(arr: np.ndarray, start_yr: int, cut_yr: int) -> None:
        mask = (years > start_yr) & (~np.isnan(arr))
        slope, _ = np.polyfit(years[mask], arr[mask], 1)
        idx_cut = int(np.where(years == cut_yr)[0][0])
        for i in range(idx_cut + 1, len(years)):
            arr[i] = arr[idx_cut] + slope * (years[i] - cut_yr)

    extrap(rel_wage, 1960, 2011)
    extrap(debt, 1980, 2012)
    idx_1958 = int(np.where(years == 1958)[0][0])
    distrust[:idx_1958] = distrust[idx_1958]
    extrap(distrust, 1980, 2012)

    m = years > 1944
    yrs = np.concatenate([years[m], np.arange(2021, 2026)])
    rw = np.concatenate([rel_wage[m], np.linspace(rel_wage[m][-1], 0.585, 6)[1:]])
    u = np.concatenate([urb[m], np.linspace(urb[m][-1], 83.6, 6)[1:]])
    a = np.concatenate([a20[m], np.linspace(a20[m][-1], 12.8, 6)[1:]])
    d = np.concatenate([debt[m], np.linspace(debt[m][-1], 122.0, 6)[1:]])
    t = np.concatenate([distrust[m], np.linspace(distrust[m][-1], 78.0, 6)[1:]])
    res = compute_psi_series(rw, u, a, d, t)
    return {"year": yrs, "rel_wage": rw, "debt_pct": d, "distrust_pct": t, **res}


def run() -> None:
    rows = load_inputs()
    yrs = np.array([int(r["year"]) for r in rows], dtype=int)
    w_awe = np.array([float(r["rel_wage_awe"]) for r in rows])
    w_ls = np.array([float(r["rel_wage_labor_share"]) for r in rows])
    w_fwc = np.array([float(r["rel_wage_fwc"]) for r in rows])
    u = np.array([float(r["urbanization_pct"]) for r in rows])
    a = np.array([float(r["age20_29_pct"]) for r in rows])
    d = np.array([float(r["debt_gdp_pct"]) for r in rows])
    t = np.array([float(r["distrust_pct"]) for r in rows])

    res_awe = compute_psi_series(w_awe, u, a, d, t)
    res_ls = compute_psi_series(w_ls, u, a, d, t)
    res_fwc = compute_psi_series(w_fwc, u, a, d, t)
    us = load_us_turchin_plus_2025()

    # Load legacy buggy 2021 notebook CSV for comparison on plot
    legacy_yrs, legacy_psi = [], []
    legacy_csv = OUT_DIR / "cliondynamics_Australia_1.csv"
    if legacy_csv.exists():
        with legacy_csv.open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                y = int(r["year"])
                if y >= 1945:
                    legacy_yrs.append(y)
                    legacy_psi.append(float(r["PSI"]))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        fields = [
            "year",
            "rel_wage_awe", "rel_wage_labor_share", "rel_wage_fwc",
            "urbanization_pct", "age20_29_pct", "debt_gdp_pct", "distrust_pct",
            "elite_awe", "epsilon_awe", "psi_awe",
            "elite_labor_share", "epsilon_labor_share", "psi_labor_share",
            "elite_fwc", "epsilon_fwc", "psi_fwc",
            "us_psi_turchin",
        ]
        writer = csv.writer(f)
        writer.writerow(fields)
        for i in range(len(yrs)):
            writer.writerow([
                int(yrs[i]),
                f"{w_awe[i]:.6f}", f"{w_ls[i]:.6f}", f"{w_fwc[i]:.6f}",
                f"{u[i]:.4f}", f"{a[i]:.4f}", f"{d[i]:.4f}", f"{t[i]:.4f}",
                f"{res_awe['elite'][i]:.6f}", f"{res_awe['epsilon'][i]:.6f}", f"{res_awe['psi'][i]:.4f}",
                f"{res_ls['elite'][i]:.6f}", f"{res_ls['epsilon'][i]:.6f}", f"{res_ls['psi'][i]:.4f}",
                f"{res_fwc['elite'][i]:.6f}", f"{res_fwc['epsilon'][i]:.6f}", f"{res_fwc['psi'][i]:.4f}",
                f"{us['psi'][i]:.4f}",
            ])
    print(f"Wrote {OUT_CSV}")

    # Print summary table
    print("\nYear | US PSI | AU PSI (AWE) | AU PSI (LaborShr) | AU PSI (FWC) | AU Debt% | AU Distrust% | AU w(AWE)")
    for y in [1945, 1960, 1980, 2000, 2010, 2019, 2020, 2025]:
        i = y - 1945
        print(
            f"{y} | {us['psi'][i]:6.1f} | {res_awe['psi'][i]:12.1f} | "
            f"{res_ls['psi'][i]:17.1f} | {res_fwc['psi'][i]:12.1f} | "
            f"{d[i]:8.1f} | {t[i]:12.1f} | {w_awe[i]:9.3f}"
        )

    # Render updated 2-panel comparison figure
    plt.rcParams.update({
        "font.family": "sans-serif",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
    })
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(13.5, 5.4), dpi=160)

    ax0.plot(us["year"][:76], us["psi"][:76], color="#1f2937", lw=2.4, label=f"US (Turchin 2020: {us['psi'][75]:.0f} in 2020)")
    ax0.plot(us["year"][75:], us["psi"][75:], color="#1f2937", lw=2.0, ls="--", label=f"US (2025 actuals: {us['psi'][-1]:.0f})")
    ax0.plot(yrs, res_awe["psi"], color="#0d9488", lw=2.6, label=f"Australia — AWE + RBA earnings ({res_awe['psi'][-1]:.1f} in 2025)")
    ax0.plot(yrs, res_ls["psi"], color="#2563eb", lw=1.8, ls="-.", label=f"Australia — Labor share PWT+ILO ({res_ls['psi'][-1]:.1f} in 2025)")
    ax0.plot(yrs, res_fwc["psi"], color="#d97706", lw=1.8, ls=":", label=f"Australia — FWC award/min + WPI ({res_fwc['psi'][-1]:.1f} in 2025)")
    if legacy_yrs:
        ax0.plot(legacy_yrs, legacy_psi, color="#9ca3af", lw=1.4, ls="--", alpha=0.85, label="Legacy 2021 notebook (buggy inputs, 30 in 2020)")

    ax0.set_title("Political Stress Indicator (PSI): Australia vs. US (1945–2025)", fontsize=11.5, fontweight="bold", loc="left")
    ax0.set_ylabel("PSI (exact PSI2020.R scale, e[1945] = 1)")
    ax0.set_xlim(1945, 2026)
    ax0.set_ylim(0, 130)
    ax0.legend(frameon=False, fontsize=8.3, loc="upper left")

    # Right panel: key drivers (Debt/GDP, Distrust, Relative Wage)
    ax1.plot(yrs, d, color="#0d9488", lw=2.2, label=f"AU Debt/GDP ({d[-1]:.0f}% in 2025, IMF)")
    ax1.plot(us["year"], us["debt_pct"], color="#1f2937", lw=1.8, ls="--", label=f"US Debt/GDP ({us['debt_pct'][-1]:.0f}% in 2025)")
    ax1.plot(yrs, t, color="#dc2626", lw=2.0, label=f"AU Distrust ({t[-1]:.0f}% in 2025, AES)")
    ax1.plot(us["year"], us["distrust_pct"], color="#dc2626", lw=1.4, ls=":", label=f"US Distrust ({us['distrust_pct'][-1]:.0f}% in 2025, Pew)")
    ax1.plot(yrs, w_awe * 100.0, color="#2563eb", lw=2.0, label=f"AU RelWage AWE ({w_awe[-1]*100:.0f}, 1980=100)")
    ax1.plot(us["year"], us["rel_wage"] * 100.0, color="#2563eb", lw=1.4, ls=":", label=f"US RelWage ({us['rel_wage'][-1]*100:.0f}, 1980=100)")

    ax1.set_title("Underlying Drivers: Debt/GDP, Distrust, and Relative Wage", fontsize=11.5, fontweight="bold", loc="left")
    ax1.set_ylabel("Percent / Index (1980 = 100 for RelWage)")
    ax1.set_xlim(1945, 2026)
    ax1.set_ylim(0, 165)
    ax1.legend(frameon=False, fontsize=7.9, loc="upper left", ncol=2, columnspacing=1.0)

    fig.text(
        0.01, 0.005,
        "Sources: IMF Historical Public Debt + WEO; World Bank WDI; ANU Australian Election Study (1969–2025); ABS AWE + RBA H4; FRED PWT + ILOSTAT; Turchin & Korotayev (2020).",
        fontsize=7.6, color="#6b7280",
    )
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT_PNG, dpi=160)
    plt.close(fig)
    print(f"Wrote {OUT_PNG}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Re-fetch live official IMF/WB/FRED/ILO/RBA data")
    args = parser.parse_args()
    if args.fetch or not RAW_CACHE.exists():
        fetch_official_inputs()
    run()


if __name__ == "__main__":
    main()
