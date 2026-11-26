"""Simulations: score the one-year test and the fairer test against a known (simulated) truth.

Each simulated hospital gets a persistent trend tau ~ N(median hospital trend, signal sd from lag-2/3 covariance);
observed growth = tau + (u_t - u_{t-1}) [+ eta_t], with each real hospital's own shrunken sigma_u (and sigma_eta).
A hospital is truly over when tau > 3.5%. 4,000 draws; numpy default_rng seed 20261126.

Writes output/simulation_results.json and output/supplementary_simulated_100_hospitals.csv.
"""
from __future__ import annotations

import json

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I does not add the script folder
import noise_model
import panel

SEED, TARGET, REPS = noise_model.SEED, noise_model.TARGET, noise_model.REPS
Z = {95: 1.645, 90: 1.2816}


def main():
    m = noise_model.build()
    H, hs, mu_tau, sd_tau = m["H"], m["hs"], m["mu_tau"], m["sd_tau"]
    rng = np.random.default_rng(SEED)
    R = dict(seed=SEED, target=TARGET, reps=REPS, truth=dict(median_trend=mu_tau, signal_sd=sd_tau))

    # ---- A. hospital truly on (one point under) the line: chance one year's growth error exceeds 1 point
    I3 = {}
    for model in ("u_only", "u_plus_eta"):
        sd = np.sqrt((hs.se2.values if model == "u_plus_eta" else 0) + 2 * hs.su2.values)
        e = rng.standard_normal((REPS, len(sd))) * sd
        I3[model] = dict(false_flag_1pt=float((e > 0.01).mean()), hospitals=int(len(sd)))
    R["fail_1pt_under_simulated"] = I3

    # ---- B. scoring sample: hospitals with baseline cost (FY2017-18..FY2019-20) and FY2023-24 Medi-Cal share
    cost = (H.TOT_OP_EXP / H.u_cmad).where(H.u_cmad > 0)
    base_cost = cost[H.fy.isin(["FY2017-18", "FY2018-19", "FY2019-20"])].groupby(H.FAC_NO).mean()
    mcal = H[H.fy == "FY2023-24"].set_index("FAC_NO").mcal_share
    S = hs.join(base_cost.rename("bc")).join(mcal.rename("mc")).dropna(subset=["bc", "mc"])
    su2, se2 = S.su2.values, S.se2.values
    n = len(S)
    I7 = {}
    for model in ("u_only", "u_plus_eta"):
        se2m = se2 if model == "u_plus_eta" else np.zeros(n)
        tau = mu_tau + sd_tau * rng.standard_normal((REPS, n))
        eta = rng.standard_normal((REPS, n, 3)) * np.sqrt(se2m)[:, None]
        u = rng.standard_normal((REPS, n, 4)) * np.sqrt(su2)[:, None]
        g = tau[:, :, None] + eta + (u[:, :, 1:] - u[:, :, :-1])  # three yearly growth observations
        g1, cum = g[:, :, -1], g.sum(axis=2)
        se1 = np.sqrt(se2m + 2 * su2)
        sec = np.sqrt(3 * se2m + 2 * su2)  # level noise telescopes over the 3-year sum
        over = tau > TARGET
        rules = {"one-year test (OHCA proposed)": g1 > TARGET}
        for c in (95, 90):
            a = g1 - Z[c] * se1 > TARGET
            rules[f"1-yr at {c}% confidence"] = a
            rules[f"fairer test: 1-yr at {c}% OR 3-yr cumulative at {c}%"] = a | (cum - Z[c] * sec > 3 * TARGET)
        for k, flag in rules.items():
            I7[f"{model} | {k}"] = dict(false_positive_share=float((flag & ~over).mean()), false_negative_share=float((~flag & over).mean()),
                                        true_positive_share=float((flag & over).mean()), share_flagged=float(flag.mean()),
                                        share_truly_over=float(over.mean()), ppv=float((flag & over).sum() / max(flag.sum(), 1)))
    R["scoring"] = dict(hospitals=n, rules=I7)

    # ---- Supplementary table: per 100 hospitals in a typical simulated year (u-only error model, as in the essay)
    rows = []
    for lab, k in (("OHCA proposed one-year test", "u_only | one-year test (OHCA proposed)"),
                   ("Fairer test (95% band or 3-year check)", "u_only | fairer test: 1-yr at 95% OR 3-yr cumulative at 95%")):
        r = I7[k]
        rows.append({"Test": lab, "Truly over target (per 100)": round(r["share_truly_over"] * 100, 1),
                     "Wrongly flagged (per 100)": round(r["false_positive_share"] * 100, 1),
                     "True overspenders caught (per 100)": round(r["true_positive_share"] * 100, 1),
                     "Share of flags that are right (PPV)": round(r["ppv"], 3)})
    pd.DataFrame(rows).to_csv(panel.OUT / "supplementary_simulated_100_hospitals.csv", index=False)
    R["supplementary_simulated_100"] = rows
    (panel.OUT / "simulation_results.json").write_text(json.dumps(R, indent=1, default=float))
    print(json.dumps(R, indent=1, default=float))


if __name__ == "__main__":
    main()
