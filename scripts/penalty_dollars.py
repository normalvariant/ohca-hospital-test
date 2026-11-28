"""Dollars over the target in each flagged hospital-year: the base OHCA would apply a penalty to.

OHCA's Board (August 2026) set penalties at 0% to 125% of the "initially commensurate amount": the difference
between what an entity actually spent and what it would have spent had it met the target. This script estimates
that amount for every flagged hospital-year in the backtest, for both tests, from the same HCAI reports.

  One year:    NPR_t * (g - T) / (1 + g)                      (spending above one year of target growth)
  Three years: NPR_t * (1 - (1 + T)^3 / prod(1 + g, 3 yrs))    (spending above three years of target growth)

NPR_t is the year's net patient revenue, g the growth in revenue per adjusted stay, T the target; amounts below zero
count as zero. A year flagged by the one-year test uses the one-year amount. A year flagged by the fairer test uses
the one-year amount when the noise band flags it and the three-year amount when the three-year window flags it
(the larger, if both). All-payer revenue, so these are estimates, not OHCA's per-payer figures.

Writes output/penalty_dollars.json and output/penalty_dollars_by_year.csv (statewide totals only).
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
from real_data_tests import rules, target_pct

CEILING = 1.25  # top of the Board's 0-125% penalty range


def main():
    m = noise_model.build()
    H, hs = m["H"].copy(), m["hs"]
    YR = panel.YRS
    H = H.sort_values(["FAC_NO", "yi"])
    ok = H.groupby("FAC_NO").yi.diff().eq(1)
    H["g"] = (np.exp(H.groupby("FAC_NO").l_all.diff().where(ok)) - 1) * 100
    coh = H[H.FAC_NO.isin(hs.index)]
    G = coh.pivot_table(index="FAC_NO", columns="fy", values="g").reindex(columns=YR[1:])
    NPR = coh.pivot_table(index="FAC_NO", columns="fy", values="NET_PT_REV").reindex(columns=YR[1:])
    cols = list(G.columns)
    tot = {k: np.zeros(len(cols)) for k in ("one_year_test", "fairer_test")}
    cnt = {k: np.zeros(len(cols), dtype=int) for k in tot}
    for f, row in G.iterrows():
        g = [None if pd.isna(x) else float(x) for x in row]
        r = rules([None if x is None else float(np.log(1 + x / 100)) for x in g], float(np.sqrt(hs.at[f, "su2"])), target_pct(f))
        T = target_pct(f) / 100
        for i, gi in enumerate(g):
            if gi is None:
                continue
            npr = float(NPR.at[f, cols[i]])
            one = max(0.0, npr * (gi / 100 - T) / (1 + gi / 100))
            three = 0.0
            if i >= 2 and g[i - 1] is not None and g[i - 2] is not None:
                p = (1 + gi / 100) * (1 + g[i - 1] / 100) * (1 + g[i - 2] / 100)
                three = max(0.0, npr * (1 - (1 + T) ** 3 / p))
            if r["draft"][i]:
                tot["one_year_test"][i] += one
                cnt["one_year_test"][i] += 1
            if r["comb"][i]:
                tot["fairer_test"][i] += max(one if r["fix1"][i] else 0.0, three if r["fix2"][i] else 0.0)
                cnt["fairer_test"][i] += 1
    R = {"years": cols, "ceiling": CEILING}
    rows = []
    for k in tot:
        base = float(tot[k].sum())
        R[k] = dict(flagged_hospital_years=int(cnt[k].sum()), base_usd=round(base), base_usd_billions=round(base / 1e9, 1),
                    max_fine_usd_billions=round(base * CEILING / 1e9, 1), max_fine_per_year_usd_billions=round(base * CEILING / len(cols) / 1e9, 1),
                    base_by_year_usd_millions=[round(v / 1e6) for v in tot[k]], flagged_by_year=[int(v) for v in cnt[k]])
        rows += [dict(test=k, fiscal_year=c, flagged_hospital_years=int(cnt[k][i]), base_usd_millions=round(tot[k][i] / 1e6),
                      max_fine_usd_millions=round(tot[k][i] * CEILING / 1e6)) for i, c in enumerate(cols)]
    pd.DataFrame(rows).to_csv(panel.OUT / "penalty_dollars_by_year.csv", index=False)
    (panel.OUT / "penalty_dollars.json").write_text(json.dumps(R, indent=1))
    print(json.dumps(R, indent=1))


if __name__ == "__main__":
    main()
