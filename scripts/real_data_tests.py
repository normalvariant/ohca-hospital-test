"""Checks on real data: the one-year test and the fairer test applied to past HCAI data, the repeat
rate of over-target years, the backtest by long-run trend (Exhibit 1), noise by size, and level persistence.

Writes output/real_data_results.json, output/exhibit1_backtest.csv, output/exhibit2_repeat.csv, output/noise_by_size.csv.
"""
from __future__ import annotations

import json
from math import log, sqrt

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I does not add the script folder
import noise_model
import panel

Z = 1.645
TARGET = 3.5  # every hospital, every year. OHCA's seven high-cost hospitals get lower targets (from 1.8%)
# starting in 2026; this backtest uses the more lenient 3.5% for all of them.
PAN = ["FY2019-20", "FY2020-21", "FY2021-22"]  # pandemic years (growth ending in these fiscal years)


def target_pct(f):
    return TARGET


def rules(glog, su, tg):
    """Per-year flags. draft: growth > target (OHCA's proposed one-year test, no tolerance).
    fix1: ln(1+g) - 1.645*sqrt(2)*sigma_u > ln(1+target).  fix2: 3-year sum of log growth - same band > 3*ln(1+target).
    comb (the fairer test) = fix1 or fix2."""
    T = log(1 + tg / 100)
    se = sqrt(2) * su
    out = {"draft": [], "fix1": [], "fix2": [], "comb": []}
    for i, x in enumerate(glog):
        if x is None or x != x:
            for k in out:
                out[k].append(None)
            continue
        d = (np.exp(x) - 1) * 100 > tg
        f1 = x - Z * se > T
        f2 = None
        if i >= 2 and all(y is not None and y == y for y in glog[i - 2:i + 1]):
            f2 = sum(glog[i - 2:i + 1]) - Z * se > 3 * T
        out["draft"].append(bool(d))
        out["fix1"].append(bool(f1))
        out["fix2"].append(None if f2 is None else bool(f2))
        out["comb"].append(bool(f1 or bool(f2)))
    return out


def mask_pandemic(r, pidx):
    """Fairer test with no pandemic year, and no three-year window touching one, allowed to flag."""
    f1 = [None if x is None else (bool(x) and i not in pidx) for i, x in enumerate(r["fix1"])]
    f2 = [None if x is None else (bool(x) and not any(j in pidx for j in range(i - 2, i + 1))) for i, x in enumerate(r["fix2"])]
    return [None if a is None else bool(a or bool(b)) for a, b in zip(f1, f2)]


def main():
    m = noise_model.build()
    H, hs = m["H"].copy(), m["hs"]
    YR = panel.YRS
    H = H.sort_values(["FAC_NO", "yi"])
    ok = H.groupby("FAC_NO").yi.diff().eq(1)
    H["g"] = (np.exp(H.groupby("FAC_NO").l_all.diff().where(ok)) - 1) * 100  # raw growth, percent
    H["g_all"] = H.groupby("FAC_NO").l_all.diff().where(ok)  # log growth
    coh = H[H.FAC_NO.isin(hs.index)]
    G = coh.pivot_table(index="FAC_NO", columns="fy", values="g").reindex(columns=YR[1:])
    cols = list(G.columns)
    pidx = [cols.index(c) for c in PAN]
    R = dict(sample=m["n"], shrinkage=m["shrink"], study_hospitals=int(len(G)))

    # ---- 1. both tests applied to every hospital-year, FY2017-18 to FY2024-25
    Gl = np.log(1 + G / 100)
    per = {}
    for f, row in Gl.iterrows():
        r = rules([None if pd.isna(x) else float(x) for x in row], float(np.sqrt(hs.at[f, "su2"])), target_pct(f))
        r["comb_xpan"] = mask_pandemic(r, pidx)
        per[f] = r
    keys = ("draft", "fix1", "fix2", "comb", "comb_xpan")

    def share(k, skip=()):
        a = b = 0
        for r in per.values():
            for i, x in enumerate(r[k]):
                if x is not None and i not in skip:
                    a += int(x)
                    b += 1
        return dict(flagged=a, of=b, share=round(a / b, 4))

    R["flag_rates"] = {k: share(k) for k in keys}
    R["flag_rates_excl_pandemic_years"] = {k: share(k, pidx) for k in ("draft", "comb")}
    R["hospitals_flagged_at_least_once"] = {k: int(sum(1 for r in per.values() if any(x for x in r[k] if x))) for k in keys}
    R["hospitals_flagged_at_least_once_excl_pandemic_years"] = {
        k: int(sum(1 for r in per.values() if any(x for i, x in enumerate(r[k]) if x and i not in pidx))) for k in ("draft", "comb")}

    # ---- 2. is a year over target followed by another? (consecutive-year pairs, raw growth)
    pts = []
    for i, c in enumerate(cols[:-1]):
        z = pd.DataFrame({"a": G[c], "b": G[cols[i + 1]]}).dropna()
        pts += [(r.a, r.b, f, c, cols[i + 1]) for f, r in z.iterrows()]
    P = pd.DataFrame(pts, columns=["a", "b", "f", "fy", "fy_next"])
    P["t"] = P.f.map(target_pct)
    n_over_unrounded = int((P.a > P.t).sum())
    P[["a", "b"]] = P[["a", "b"]].round(1)  # the essay compared growth rounded to 0.1 point (as charted) with the target
    over, notover = P[P.a > P.t], P[P.a <= P.t]
    Px = P[~P.fy.isin(PAN) & ~P.fy_next.isin(PAN)]
    ox, nx = Px[Px.a > Px.t], Px[Px.a <= Px.t]
    R["repeat"] = dict(n_pairs=int(len(P)), n_over=int(len(over)), n_over_unrounded_growth=n_over_unrounded,over_next_given_over=round(float((over.b > over.t).mean()), 4),
                       over_next_given_not=round(float((notover.b > notover.t).mean()), 4), not_over_next=round(float((over.b <= over.t).mean()), 4),
                       below_target_next=round(float((over.b < over.t).mean()), 4),
                       xpan_n_pairs=int(len(Px)), xpan_over_next_given_over=round(float((ox.b > ox.t).mean()), 4),
                       xpan_over_next_given_not=round(float((nx.b > nx.t).mean()), 4))

    # Exhibit 2: "A year over the target is less likely than other years to be followed by another"
    ex2 = [{"This year": "Over the target", "Years": int(len(over)), "Share followed by a year over the target": R["repeat"]["over_next_given_over"],
            "Years, pandemic years excluded": int(len(ox)), "Share, pandemic years excluded": R["repeat"]["xpan_over_next_given_over"]},
           {"This year": "Not over the target", "Years": int(len(notover)), "Share followed by a year over the target": R["repeat"]["over_next_given_not"],
            "Years, pandemic years excluded": int(len(nx)), "Share, pandemic years excluded": R["repeat"]["xpan_over_next_given_not"]}]
    pd.DataFrame(ex2).to_csv(panel.OUT / "exhibit2_repeat.csv", index=False)
    R["exhibit2_repeat"] = dict(pairs=int(len(P)), hospitals=int(P.f.nunique()), rows=ex2)

    # ---- 3. fail rate one point under target (analytic, each hospital's own sigma_u); and on non-pandemic years only
    su = np.sqrt(hs.su2.values)
    R["fail_1pt_under"] = dict(mean_over_hospitals=round(float(np.mean(1 - norm.cdf(0.01 / (np.sqrt(2) * su)))), 4),
                               at_median_sigma_u=round(float(1 - norm.cdf(0.01 / (np.sqrt(2) * np.sqrt(hs.su2.median())))), 4))
    Gd2 = Gl.sub(Gl.mean(), axis=1)
    lo2, hi2 = np.nanpercentile(Gd2.values, [1, 99])
    Gd2 = Gd2.where((Gd2 > lo2) & (Gd2 < hi2))
    a_, b_ = [], []
    for i in range(1, len(cols)):
        if cols[i] in PAN or cols[i - 1] in PAN:
            continue
        z = pd.DataFrame({"a": Gd2[cols[i - 1]], "b": Gd2[cols[i]]}).dropna()
        a_ += list(z.a)
        b_ += list(z.b)
    a_, b_ = np.array(a_), np.array(b_)
    cov1 = float(np.mean(a_ * b_) - a_.mean() * b_.mean())
    su_x = sqrt(max(-cov1, 0))
    R["fail_1pt_under"]["excl_pandemic_years_statewide"] = round(float(1 - norm.cdf(0.01 / (sqrt(2) * su_x))), 4)
    R["fail_1pt_under"]["sigma_u_excl_pandemic_pct"] = round(su_x * 100, 2)
    R["lag1_correlation"] = dict(year_demeaned_B=round(m["M"]["B_pooled"]["rho1"], 4), excl_pandemic=round(cov1 / float(np.var(np.r_[a_, b_])), 4))

    # ---- 4. level persistence: log revenue per adjusted stay, year t vs t+1
    Hc = H[H.FAC_NO.isin(hs.index)]
    d = Hc[["FAC_NO", "yi", "l_all"]].dropna()
    nxt = d.copy()
    nxt["yi"] -= 1
    pr = d.merge(nxt, on=["FAC_NO", "yi"], suffixes=("", "_n"))
    R["level_correlation"] = dict(r=round(float(np.corrcoef(pr.l_all, pr.l_all_n)[0, 1]), 4), n_pairs=int(len(pr)), n_hosp=int(pr.FAC_NO.nunique()))

    # ---- 5. noise by size (discharge fifths)
    C = H[H.FAC_NO.isin(hs.index) & H.g_all.notna()].copy()
    lo, hi = C.g_all.quantile([.01, .99])
    C = C[C.g_all.between(lo, hi)]
    S5 = C.groupby("FAC_NO").agg(n=("g_all", "size"), var=("g_all", lambda s: s.var(ddof=1)), dis=("DIS_TOT", "mean"))
    S5 = S5[S5.n >= 5].copy()
    S5["sig_u"] = np.sqrt(0.9 * S5["var"] / 2)
    S5 = S5[S5.sig_u > 0]
    S5["bin"] = pd.qcut(S5.dis, 5)
    tab5 = []
    for bn, x in S5.groupby("bin", observed=True):
        s = float(np.sqrt((x.sig_u ** 2).median()))
        tab5.append(dict(discharges=f"{int(bn.left):,}-{int(bn.right):,}", hospitals=int(len(x)), median_sigma_u_pct=round(s * 100, 2),
                         band_95_pts=round(Z * sqrt(2) * s * 100, 1), p_fail_1pt_under=round(float(1 - norm.cdf(0.01 / (sqrt(2) * s))), 3)))
    R["noise_by_size"] = tab5
    pd.DataFrame(tab5).to_csv(panel.OUT / "noise_by_size.csv", index=False)

    # ---- 6. Exhibit 1: backtest by long-run trend (hospitals with 7+ years of levels)
    Lv = Hc.pivot_table(index="FAC_NO", columns="fy", values="l_all")
    G2 = Hc.pivot_table(index="FAC_NO", columns="fy", values="g_all").reindex(columns=YR[1:])
    rows = []
    for f, row in G2.iterrows():
        lv = Lv.loc[f].dropna()
        if len(lv) < 7:
            continue
        yrs = YR.index(lv.index[-1]) - YR.index(lv.index[0])
        trend = (lv.iloc[-1] - lv.iloc[0]) / yrs
        s = float(np.sqrt(hs.at[f, "su2"]))
        t = log(1 + target_pct(f) / 100)
        rr = rules([None if pd.isna(x) else float(x) for x in row], s, target_pct(f))
        rr["comb_xpan"] = mask_pandemic(rr, pidx)
        rows.append(dict(fac=f, trend=trend, trend_se=sqrt(2) * s / yrs, t=t, **{k: sum(1 for x in rr[k] if x) for k in rr},
                         first_comb=next((i for i, x in enumerate(rr["comb"]) if x), None)))
    B = pd.DataFrame(rows)
    B["class"] = np.select([B.trend > B.t + 0.01, B.trend > B.t, B.trend > B.t - 0.01], ["over by >1 pt a year", "over by 0-1 pt", "under by 0-1 pt"], "under by >1 pt")
    labels = {"over by >1 pt a year": "More than 1 point a year over target", "over by 0-1 pt": "0-1 point over",
              "under by 0-1 pt": "0-1 point under", "under by >1 pt": "More than 1 point under"}
    tab7 = []
    for cl, lab in labels.items():
        x = B[B["class"] == cl]
        tab7.append({"True trend over the period": lab, "Hospitals": int(len(x)),
                     "OHCA proposed (flagged at least once)": round(float((x.draft > 0).mean()), 3),
                     "Fairer test (flagged at least once)": round(float((x.comb > 0).mean()), 3),
                     "Fairer test, pandemic years set aside": round(float((x.comb_xpan > 0).mean()), 3),
                     "Average flags, OHCA proposed": round(float(x.draft.mean()), 1), "Average flags, fairer test": round(float(x.comb.mean()), 1)})
    pd.DataFrame(tab7).to_csv(panel.OUT / "exhibit1_backtest.csv", index=False)
    big = B[B.trend > B.t + 0.02]
    o1 = B[B["class"] == "over by >1 pt a year"]
    R["exhibit1_backtest"] = dict(hospitals=int(len(B)), median_trend_noise_pts=round(float(B.trend_se.median() * 100), 2), table=tab7,
                                  over_by_1pt=dict(hospitals=int(len(o1)), fairer_caught=int((o1.comb > 0).sum()), draft_caught=int((o1.draft > 0).sum()),
                                                   fairer_caught_excl_pandemic=int((o1.comb_xpan > 0).sum()),
                                                   mean_year_first_flag_fairer=round(float(o1[o1.first_comb.notna()].first_comb.mean() + 1), 2)),
                                  over_by_2pt=dict(hospitals=int(len(big)), fairer_caught=int((big.comb > 0).sum()), draft_caught=int((big.draft > 0).sum())))
    (panel.OUT / "real_data_results.json").write_text(json.dumps(R, indent=1, default=float))
    print(json.dumps(R, indent=1, default=float))


if __name__ == "__main__":
    main()
