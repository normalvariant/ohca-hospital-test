"""Compare the all-payer stand-in with payer-specific numbers.

1. OHCA's own hospital-level file (Hospital Cost Data, updated June 2025, from
   https://hcai.ca.gov/document/ohca-hospital-cost-data-set/): commercial inpatient net patient revenue
   per case-mix-adjusted discharge, 2019-2023. Matched to the HCAI panel by hospital name; OHCA's year
   `cy` lines up with the HCAI report for fiscal year cy to cy+1 (checked against discharge counts).
2. A payer split of the stand-in from the same public HCAI reports: each payer's net revenue over its
   share (by gross charges) of the hospital's case-mix-adjusted, outpatient-adjusted discharges; and an
   outpatient-only version (each payer's outpatient net revenue per outpatient visit, no intensity adjustment).

For each series: the typical within-hospital bounce (median within-hospital SD of year-demeaned growth),
the bounce-back (lag-1 correlation of year-demeaned growth), and the proposed test's flag rates at 3.5%.
Writes output/ohca_comparison.json.
"""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from panel import OUT, RAW, load_panel

OHCA_FILE = RAW / "ohca_hospital_cost" / "Hospital-Cost-Data-Updated-June-2025.csv"
TARGET = 3.5


def norm(s) -> str:
    return re.sub(r"[^A-Z0-9 ]", "", str(s).upper()).strip()


def growth(d: pd.DataFrame, col: str, ycol: str) -> pd.Series:
    d = d.sort_values(["FAC_NO", ycol])
    prev, py = d.groupby("FAC_NO")[col].shift(), d.groupby("FAC_NO")[ycol].shift()
    return pd.Series(np.where((py == d[ycol] - 1) & (prev > 0) & (d[col] > 0), (d[col] / prev - 1) * 100, np.nan), index=d.index)


def summarize(d: pd.DataFrame, g: str, ycol: str) -> dict:
    d = d[["FAC_NO", ycol, g]].dropna().rename(columns={g: "g"})
    d = d[d.g.abs() < 200].sort_values(["FAC_NO", ycol])
    d["gd"] = d.g - d.groupby(ycol).g.transform("median")
    lag, ly = d.groupby("FAC_NO").gd.shift(), d.groupby("FAC_NO")[ycol].shift()
    ok = ly == d[ycol] - 1
    return dict(n=int(len(d)), hospitals=int(d.FAC_NO.nunique()), median_growth=round(float(d.g.median()), 2),
                within_hospital_sd=round(float(d.groupby("FAC_NO").gd.std().median()), 1),
                lag1=round(float(np.corrcoef(d.gd[ok], lag[ok])[0, 1]), 2),
                share_over_10pct=round(float((d.g.abs() > 10).mean()), 3),
                flag_rate=round(float((d.g > TARGET).mean()), 3),
                hospitals_flagged_at_least_once=round(float(d.assign(f=d.g > TARGET).groupby("FAC_NO").f.any().mean()), 3))


def main() -> None:
    H = load_panel()
    H["endyr"] = H.fy.str[2:6].astype(int) + 1
    gross = H.GR_IP_TOT + H.GR_OP_TOT
    for p, k in (("THRD", "commercial"), ("MCAR", "medicare"), ("MCAL", "medi_cal")):
        g = sum(H[f"GR_{s}_{p}_{t}"] for s in ("IP", "OP") for t in ("TR", "MC"))
        H["v_" + k] = (H[f"NETRV_{p}_TR"] + H[f"NETRV_{p}_MC"]) / (H.u_cmad * g / gross)
        # outpatient only: the payer's net revenue times its outpatient share of gross charges, per outpatient visit
        # (no visit-intensity adjustment: OHCA's comes from the restricted claims database)
        op = sum(H[f"GR_OP_{p}_{t}"] for t in ("TR", "MC")) / g
        H["op_" + k] = (H[f"NETRV_{p}_TR"] + H[f"NETRV_{p}_MC"]) * op / (H[f"VIS_{p}_TR"].fillna(0) + H[f"VIS_{p}_MC"].fillna(0))
    H = H.replace([np.inf, -np.inf], np.nan)
    keys = ["cmad", "commercial", "medicare", "medi_cal", "op_commercial", "op_medicare", "op_medi_cal"]
    for k in keys:
        H["g_" + k] = growth(H, k if k.startswith("op_") else "v_" + k, "endyr")
    R = {"payer_split": {k: summarize(H, "g_" + k, "endyr") for k in keys}}

    O = pd.read_csv(OHCA_FILE)
    O["nm"], H["nm"] = O.hospital_name.map(norm), H.FAC_NAME.map(norm)
    M = O.assign(endyr=O.cy + 1).merge(H[["nm", "endyr", "FAC_NO", "v_cmad", "DIS_TOT"]], on=["nm", "endyr"])
    M = M[(M.ip_npr_per_cmad_thrd > 0) & (M.v_cmad > 0)].copy()
    M["g_ohca"], M["g_all"] = growth(M, "ip_npr_per_cmad_thrd", "endyr"), growth(M, "v_cmad", "endyr")
    G = M.dropna(subset=["g_ohca", "g_all"])
    G = G[G.g_ohca.abs() < 200]
    a, b = G.g_ohca > TARGET, G.g_all > TARGET
    R["ohca_file"] = dict(
        matched_hospital_years=int(len(M)), discharge_correlation=round(float(np.corrcoef(M.dis_tot, M.DIS_TOT)[0, 1]), 3),
        ohca_commercial_inpatient=summarize(G, "g_ohca", "endyr"), all_payer_same_rows=summarize(G, "g_all", "endyr"),
        growth_correlation=round(float(np.corrcoef(G.g_ohca, G.g_all)[0, 1]), 3),
        flag_agreement=round(float((a == b).mean()), 3),
        flag_counts=dict(both=int((a & b).sum()), ohca_only=int((a & ~b).sum()), all_payer_only=int((~a & b).sum()), neither=int((~a & ~b).sum())))
    (OUT / "ohca_comparison.json").write_text(json.dumps(R, indent=2) + "\n")
    print(json.dumps(R, indent=2))


if __name__ == "__main__":
    main()
