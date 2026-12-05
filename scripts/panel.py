"""Build the hospital-year panel from public HCAI annual disclosure files (FY2016-17 to FY2024-25).

Measure: net patient revenue per case-mix-adjusted, outpatient-adjusted discharge (an all-payer stand-in
for OHCA's per-payer-market measure). Also builds the ownership groups used to pool each hospital's noise.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "output"

FILES = {"FY2016-17": "hadr-2016-2017.xls", "FY2017-18": "hadr-17-18.xlsx", "FY2018-19": "hadr-18-19.xlsx", "FY2019-20": "hadr-19-20.xlsx",
         "FY2020-21": "hadr-20-21.xlsx", "FY2021-22": "hadr-2021-2022.xlsx", "FY2022-23": "hadr-2022-2023.xlsx", "FY2023-24": "hadr-2023-2024.xlsx",
         "FY2024-25": "hadr-2024-2025.xlsx"}
YRS = list(FILES)
YI = {y: i for i, y in enumerate(YRS)}
CMI_FILE = RAW / "hcai_case_mix" / "casemixindex_1996_2025.xlsx"
HQAF_VII = RAW / "dhcs_hqaf" / "HQAF-VII-Fee-and-Payment-Model-CY-2022.xls"
HQAF_VIII = RAW / "dhcs_hqaf" / "HQAF-VIII-Fee-Payment-Model-CY-2023-24.xlsx"

NUM = ["DAY_PER", "BED_LIC", "NET_PT_REV", "OTH_OP_REV", "TOT_OP_EXP", "TOT_CAP_REV", "DIS_TOT", "GR_PT_REV", "GR_IP_TOT", "GR_OP_TOT", "DAY_TOT",
       "DAY_MCAL_TR", "DAY_MCAL_MC", "DISP_855"] + [f"NETRV_{p}_{t}" for p in ("THRD", "MCAR", "MCAL") for t in ("TR", "MC")] + \
      [f"GR_{s}_{p}_{t}" for s in ("IP", "OP") for p in ("THRD", "MCAR", "MCAL") for t in ("TR", "MC")] + \
      [f"{k}_{p}_{t}" for k in ("DIS", "VIS") for p in ("THRD", "MCAR", "MCAL") for t in ("TR", "MC")]  # payer stays and visits (ohca_comparison.py)


def read(f: str) -> pd.DataFrame:
    p = RAW / "hcai_annual_selected" / f
    if f.endswith(".xls"):
        import xlrd
        s = xlrd.open_workbook(p).sheet_by_index(0)
        return pd.DataFrame([s.row_values(i) for i in range(1, s.nrows)], columns=[str(c).strip() for c in s.row_values(0)])
    return pd.read_excel(p)


def norm_owner(o) -> str:
    o = re.sub(r"[.,]", "", str(o).upper())
    o = re.sub(r"\b(INC|CORPORATION|CORP|LLC|THE)\b", "", o)
    o = re.sub(r"\s+-\s+.*$", "", o)
    return re.sub(r"\s+", " ", o).strip()


def norm_ccn(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    s = str(v).strip().replace("-", "").upper()
    return s.zfill(6) if s else None


def norm_id(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    s = str(v).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s or None


def load_panel() -> pd.DataFrame:
    """General acute hospitals, not Kaiser, full-year reports (DAY_PER >= 360), NPR > 0."""
    fr = []
    for y, f in FILES.items():
        d = read(f)
        d = d[pd.to_numeric(d.get("FAC_NO"), errors="coerce").notna()].copy()
        for c in NUM:
            d[c] = pd.to_numeric(d.get(c), errors="coerce")
        d["fy"] = y
        fr.append(d.reindex(columns=["FAC_NO", "FAC_NAME", "OWNER", "TYPE_CARE", "TYPE_HOSP", "TYPE_CNTRL", "END_DATE", "fy"] + NUM))
    H = pd.concat(fr, ignore_index=True)
    H["FAC_NO"] = H.FAC_NO.astype(float).astype(int).astype(str)
    H = H[(H.TYPE_CARE.astype(str).str.strip() == "General") & (H.TYPE_HOSP.astype(str).str.strip() != "Kaiser") & (H.DAY_PER >= 360) & (H.NET_PT_REV > 0)].copy()
    H = H.drop_duplicates(["FAC_NO", "fy"])
    cmi = pd.read_excel(CMI_FILE, dtype={"oshpd_id": str}).assign(f6=lambda x: x.oshpd_id.str.zfill(6)).set_index("f6")
    H["cmi"] = pd.to_numeric([cmi.at[f[-6:], f"FY{int(y[2:6]) + 1}"] if f[-6:] in cmi.index else np.nan for f, y in zip(H.FAC_NO, H.fy)], errors="coerce")
    H["opf"] = H.GR_PT_REV / H.GR_IP_TOT  # HCAI outpatient adjustment factor
    H["u_ad"] = H.DIS_TOT * H.opf  # adjusted discharges
    H["u_cmad"] = H.u_ad * H.cmi  # case-mix-adjusted, outpatient-adjusted discharges
    gross = H.GR_IP_TOT + H.GR_OP_TOT
    H["v_cmad"] = H.NET_PT_REV / H.u_cmad  # the measure: revenue per adjusted stay
    p = "THRD"  # commercial, used only for a robustness moment
    g = sum(H[f"GR_{s}_{p}_{t}"] for s in ("IP", "OP") for t in ("TR", "MC"))
    H["v_thrd"] = (H[f"NETRV_{p}_TR"] + H[f"NETRV_{p}_MC"]) / (H.u_cmad * g / gross)
    H["mcal_share"] = (H.DAY_MCAL_TR + H.DAY_MCAL_MC) / H.DAY_TOT
    H["cap_share"] = (H.TOT_CAP_REV.fillna(0) / H.NET_PT_REV).clip(lower=0)
    H["owner_n"] = H.OWNER.map(norm_owner)
    H["yi"] = H.fy.map(YI)
    H = H.replace([np.inf, -np.inf], np.nan).sort_values(["FAC_NO", "yi"])
    return H.reset_index(drop=True)


def hqaf_hospital_type() -> pd.Series:
    """DHCS HQAF fee-model hospital type (1/2 = public) by HCAI FAC_NO, matched to FY2023-24 HCAI reports."""
    import openpyxl
    import xlrd
    p = xlrd.open_workbook(HQAF_VII).sheet_by_name("Modeled Fee & Pmnts by Provider")
    hdr = next(i for i in range(p.nrows) if str(p.row_values(i)[0]).strip().lower().startswith("oshpd id"))
    recs = []
    for i in range(hdr + 1, p.nrows):
        r = p.row_values(i)
        if not str(r[0]).replace(".0", "").strip().isdigit():
            continue
        recs.append(dict(hcai_id=str(int(float(r[0]))), ccn=norm_ccn(int(float(r[2]))) if str(r[2]).strip() else None, hosp_type=r[3], year=2022))
    wb = openpyxl.load_workbook(HQAF_VIII, read_only=True, data_only=True)
    for yr in ("2023", "2024"):
        ws = wb[next(s for s in wb.sheetnames if s.strip().startswith("Fee and Payment Summary") and yr in s)]
        for r in ws.iter_rows(min_row=41, values_only=True):
            if r is None or r[0] in (None, "") or not str(r[0]).strip().replace(".0", "").isdigit():
                continue
            recs.append(dict(hcai_id=r[0], ccn=norm_ccn(r[2]), hosp_type=r[3], year=int(yr)))
    hq = pd.DataFrame(recs)
    hq["hcai_id"] = hq.hcai_id.map(norm_id)
    meta = hq.dropna(subset=["hcai_id"]).sort_values("year").groupby("hcai_id").last()[["ccn", "hosp_type"]]
    by_ccn = {}
    for hid, r in meta.iterrows():
        if r.ccn:
            by_ccn.setdefault(r.ccn, []).append(hid)
    d = pd.read_excel(RAW / "hcai_annual_selected" / FILES["FY2023-24"])
    d = d[d.FAC_NO.notna()].copy()
    d["fac_no"], d["ccn"] = d.FAC_NO.map(norm_id), d["MCAR_PRO#"].map(norm_ccn)
    out = {}
    for r in d.itertuples():
        m = r.fac_no if r.fac_no in meta.index else (by_ccn[r.ccn][0] if r.ccn in by_ccn and len(by_ccn[r.ccn]) == 1 else None)
        if isinstance(m, str) and m and r.fac_no not in out:
            out[r.fac_no] = pd.to_numeric(meta.at[m, "hosp_type"], errors="coerce")
    return pd.Series(out, dtype=float)


def ownership_groups(H: pd.DataFrame) -> pd.Series:
    """FAC_NO -> ownership group, from the FY2023-24 HCAI file (control type, teaching, system size, capitation)."""
    sel = read(FILES["FY2023-24"])
    sel = sel[pd.to_numeric(sel.FAC_NO, errors="coerce").notna()].copy()
    sel["FAC_NO"] = sel.FAC_NO.astype(float).astype(int).astype(str)
    base = sel[(sel.TYPE_CARE.astype(str).str.strip() == "General")].drop_duplicates("FAC_NO")
    base = base[base.TYPE_HOSP.astype(str).str.strip() != "Kaiser"][["FAC_NO", "OWNER", "TYPE_CNTRL", "TEACH_RURL", "NET_PT_REV"]].copy()
    cap = H[H.fy == "FY2024-25"].groupby("FAC_NO").cap_share.first()
    base["cap_latest"] = base.FAC_NO.map(cap)
    base.loc[base.cap_latest.isna(), "cap_latest"] = base.FAC_NO.map(H[H.fy == "FY2023-24"].groupby("FAC_NO").cap_share.first())
    base["system"] = base.OWNER.map(norm_owner)
    nsys = base.groupby("system").FAC_NO.transform("size")
    base["hqaf_type"] = base.FAC_NO.map(hqaf_hospital_type())
    ctl = base.TYPE_CNTRL.astype(str).str.strip()
    teach = base.TEACH_RURL.astype(str).str.upper().str.contains("TEACH")
    uc = base.system.str.contains("UNIVERSITY OF CALIFORNIA")

    def grp(i):
        if ctl[i] == "Investor":
            return "1 Investor-owned"
        if uc[i] or teach[i]:
            return "3 Academic / teaching"
        if ctl[i] == "District":
            return "2b Public: district"
        if ctl[i] in ("City/County", "State") or base.hqaf_type[i] in (1, 2):
            return "2a Public: county/state"
        if (base.cap_latest[i] or 0) >= 0.10:
            return "6 Integrated / delegated-risk NFP"
        if nsys[i] >= 2:
            return "4 Community NFP in multi-hospital system"
        return "5 Independent NFP"

    base["group"] = [grp(i) for i in base.index]
    return base.set_index("FAC_NO").group
