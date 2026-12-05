"""Re-download the public input files (they are already included under data/raw/).
Usage: python -I scripts/download_data.py [--force]. Checks SHA-256 against data/SHA256SUMS."""
from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://data.chhs.ca.gov/dataset/ea0c8ca9-023e-46a3-b95b-b9d4ab8ec195/resource"
URLS = {  # HCAI Hospital Annual Financial Disclosure Report, selected data (CHHS Open Data Portal)
    "hcai_annual_selected/hadr-2016-2017.xls": f"{BASE}/30a68091-5935-4811-bc9a-1682f5d06a22/download/hadr-2016-2017.xls",
    "hcai_annual_selected/hadr-17-18.xlsx": f"{BASE}/6d971588-0321-410f-8def-6ac2eacbb682/download/hadr-17-18.xlsx",
    "hcai_annual_selected/hadr-18-19.xlsx": f"{BASE}/e2b51a4b-62a1-4af4-8f15-52422deabad5/download/hadr-18-19.xlsx",
    "hcai_annual_selected/hadr-19-20.xlsx": f"{BASE}/f1aaf6ec-f9f0-4c24-bacf-83882c29728a/download/hadr-19-20.xlsx",
    "hcai_annual_selected/hadr-20-21.xlsx": f"{BASE}/d30305d9-b150-43fb-8d99-2189fe5af87d/download/hadr-20-21.xlsx",
    "hcai_annual_selected/hadr-2021-2022.xlsx": f"{BASE}/a6745a1c-7edb-47b2-a483-cd003a6293e5/download/hadr-2021-2022.xlsx",
    "hcai_annual_selected/hadr-2022-2023.xlsx": f"{BASE}/7ce592fc-88da-4a72-9ec8-60f0efa6c844/download/hadr-2022-2023.xlsx",
    "hcai_annual_selected/hadr-2023-2024.xlsx": f"{BASE}/a1131ab8-1460-4568-9e8c-789f8db0caed/download/hadr-2023-2024.xlsx",
    "hcai_annual_selected/hadr-2024-2025.xlsx": f"{BASE}/072acd1d-5f12-4074-a9d7-757d76d88593/download/hadr-2024-2025.xlsx",
}
MANUAL = {  # no stable direct link recorded; download from these pages
    "hcai_case_mix/casemixindex_1996_2025.xlsx": "https://data.chhs.ca.gov/dataset/case-mix-index",
    "dhcs_hqaf/HQAF-VII-Fee-and-Payment-Model-CY-2022.xls": "https://www.dhcs.ca.gov/providers-partners/hospital-quality-assurance-fee-program-hqaf/",
    "dhcs_hqaf/HQAF-VIII-Fee-Payment-Model-CY-2023-24.xlsx": "https://www.dhcs.ca.gov/providers-partners/hospital-quality-assurance-fee-program-hqaf/",
    "ohca_hospital_cost/Hospital-Cost-Data-Updated-June-2025.csv": "https://hcai.ca.gov/document/ohca-hospital-cost-data-set/",
}


def main():
    raw, force = ROOT / "data" / "raw", "--force" in sys.argv
    sums = dict(reversed(l.split("  ", 1)) for l in (ROOT / "data" / "SHA256SUMS").read_text().splitlines() if l.strip())
    for rel, url in URLS.items():
        p = raw / rel
        if p.exists() and not force:
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        print("downloading", url)
        urllib.request.urlretrieve(url, p)
    for rel, page in MANUAL.items():
        if not (raw / rel).exists():
            print(f"missing {rel}: download it from {page}")
    for rel, h in sums.items():
        p = ROOT / rel
        got = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else "missing"
        print(("ok      " if got == h else "CHANGED ") + rel)


if __name__ == "__main__":
    main()
