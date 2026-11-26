"""Growth measure, noise decomposition and each hospital's shrunken level-noise variance.

Model: g_it = tau_i + eta_it + u_it - u_i,t-1
  tau = persistent trend, eta = one-off real shock, u = level noise that reverses the next year.
Exposes build() -> dict with the panel (H), moments (M), the year-demeaned growth frame (d_all),
the per-hospital noise table (hs, 295 hospitals) and the trend distribution used by the simulations.
"""
from __future__ import annotations

import warnings

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I does not add the script folder
import panel

warnings.filterwarnings("ignore")
SEED, TARGET, MIN, REPS = 20261126, 0.035, 11, 4000


def prep(H, col, trim=True):
    """year-demeaned growth (unweighted and revenue-weighted year means), winsorised p1/p99 first."""
    d = H[["FAC_NO", "yi", "size_t", "w", col]].dropna().rename(columns={col: "g"}).copy()
    if trim:
        lo, hi = np.percentile(d.g, [1, 99])
        d["g"] = d.g.clip(lo, hi)
    d["gu"] = d.g - d.groupby("yi").g.transform("mean")
    d["gw"] = d.g - d.groupby("yi").apply(lambda x: np.average(x.g, weights=x.w)).reindex(d.yi).values
    return d


def moments(d, gc="gu"):
    """(A) within-hospital (hospital-demeaned) pooled moments; (B) year-demeaned moments without hospital
    demeaning, where the lag-2/3 covariance identifies the variance of the persistent trend."""
    x = d.copy()
    x["dev"] = x[gc] - x.groupby("FAC_NO")[gc].transform("mean")
    out = {}
    for lab, v in (("A_within", "dev"), ("B_pooled", gc)):
        piv = x.pivot_table(index="FAC_NO", columns="yi", values=v)

        def cov(k):
            a, b = piv, piv.shift(-k, axis=1)
            m = (a.notna() & b.notna()).values.astype(float)
            return np.nansum(a.values * b.values * m) / m.sum()

        var, c1, c2, c3 = (cov(k) for k in range(4))
        out[lab] = dict(var=var, cov1=c1, cov2=c2, cov3=c3, rho1=c1 / var, rho2=c2 / var, rho3=c3 / var)
    A, B = out["A_within"], out["B_pooled"]
    su2 = max(-A["cov1"], 0.0)
    out["sigma_u2_within"] = su2
    out["sigma_eta2_within"] = max(A["var"] - 2 * su2, 0.0)
    vt = max(np.nanmean([B["cov2"], B["cov3"]]), 0.0)
    out["B_var_tau"] = vt
    return out


def build():
    H = panel.load_panel()
    H = H.drop_duplicates(["FAC_NO", "fy"]).sort_values(["FAC_NO", "yi"]).copy()
    H["l_all"] = np.log(H.v_cmad.where(H.v_cmad > 0))
    H["l_comm"] = np.log(H.v_thrd.where(H.v_thrd > 0))
    grp = H.groupby("FAC_NO")
    consec = grp.yi.diff().eq(1)
    for c in ("all", "comm"):
        H[f"d_{c}"] = grp[f"l_{c}"].diff().where(consec)
    n = dict(hospital_years=int(len(H)), hospitals=int(H.FAC_NO.nunique()), growth_obs=int(H.d_all.notna().sum()),
             growth_hospitals=int(H.loc[H.d_all.notna(), "FAC_NO"].nunique()), cmi_match_rate=float(H.cmi.notna().mean()))
    last = H.sort_values("yi").groupby("FAC_NO").tail(1).set_index("FAC_NO")
    size_t = pd.qcut(last.BED_LIC.rank(method="first"), 3, labels=["small", "medium", "large"]).astype(str)
    H["size_t"] = H.FAC_NO.map(size_t)
    H["w"] = H.FAC_NO.map(H.groupby("FAC_NO").NET_PT_REV.mean())  # revenue weight = hospital mean NPR

    d_all = prep(H, "d_all")
    M = moments(d_all)
    vt = M["B_var_tau"]

    # per-hospital variance, shrunk (empirical Bayes) toward its ownership group x bed-size tercile pool
    GMAP = panel.ownership_groups(H)
    hs = d_all.groupby("FAC_NO").agg(s2=("gu", lambda v: v.var(ddof=1)), df=("gu", lambda v: v.size - 1), size_t=("size_t", "first"), w=("w", "first"))
    hs = hs[hs.df >= 2]
    hs["group"] = hs.index.map(GMAP).fillna("unassigned")
    hs["cell"] = hs.group + " | " + hs.size_t
    small = hs.cell.map(hs.cell.value_counts()) < MIN
    hs.loc[small, "cell"] = hs.loc[small, "group"]  # cells under 11 hospitals collapse to the group
    cs = hs.groupby("cell").apply(lambda x: (x.s2 * x.df).sum() / x.df.sum())
    hs["pool"] = hs.cell.map(cs)
    ratio = hs.s2 / hs.pool
    h_het = max(float(ratio.var() - np.mean(2 / hs.df)), 1e-3)
    d0 = float(min(2 / h_het, 200))
    hs["s2_shr"] = (hs.df * hs.s2 + d0 * hs.pool) / (hs.df + d0)
    fu = 2 * M["sigma_u2_within"] / M["A_within"]["var"]  # share of within variance that is level noise (~0.90)
    hs["su2"], hs["se2"] = fu * hs.s2_shr / 2, (1 - fu) * hs.s2_shr
    hm = H.groupby("FAC_NO").d_all.mean().reindex(hs.index)
    mu_tau, sd_tau = float(hm.median()), float(np.sqrt(vt))
    shrink = dict(prior_df=d0, share_within_var_level_noise=fu, hospitals=int(len(hs)), cells=int(hs.cell.nunique()),
                  sigma_u_median=float(np.sqrt(hs.su2).median()), median_trend=mu_tau, signal_sd=sd_tau)
    return dict(H=H, d_all=d_all, M=M, hs=hs, n=n, shrink=shrink, mu_tau=mu_tau, sd_tau=sd_tau, groups=GMAP)
