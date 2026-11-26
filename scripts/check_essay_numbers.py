"""Compare every number the essay cites against the outputs of real_data_tests.py and simulations.py.
Writes output/essay_numbers.md and exits non-zero if any number fails to reproduce."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "output"
R = json.loads((OUT / "real_data_results.json").read_text())
S = json.loads((OUT / "simulation_results.json").read_text())
sim = S["scoring"]["rules"]
one, fair = sim["u_only | one-year test (OHCA proposed)"], sim["u_only | fairer test: 1-yr at 95% OR 3-yr cumulative at 95%"]
bt = R["exhibit1_backtest"]
half_up = lambda v: int(v + 0.5 + 1e-9)  # the essay rounds halves up (37 of 40 = 92.5% -> 93%)
pct = lambda x: f"{half_up(x * 100)}%"
per100 = lambda x: f"{half_up(x * 100)}"

# (essay text, essay value, reproduced value, producing script, output key)
rows = [
    ("Hospitals flagged at least once, one-year test", "291 of 295",
     f"{R['hospitals_flagged_at_least_once']['draft']} of {R['study_hospitals']}", "real_data_tests.py", "hospitals_flagged_at_least_once.draft"),
    ("Hospital-years flagged, one-year test", "970 of 2,255",
     f"{R['flag_rates']['draft']['flagged']} of {R['flag_rates']['draft']['of']:,}", "real_data_tests.py", "flag_rates.draft"),
    ("  as a share", "43%", pct(R["flag_rates"]["draft"]["share"]), "real_data_tests.py", "flag_rates.draft.share"),
    ("  excluding the pandemic years", "39%", pct(R["flag_rates_excl_pandemic_years"]["draft"]["share"]), "real_data_tests.py", "flag_rates_excl_pandemic_years.draft"),
    ("Wrongly flagged per 100 hospitals in a year, one-year test", "28", per100(one["false_positive_share"]), "simulations.py", "scoring.rules[u_only | one-year test]"),
    ("Wrongly flagged per 100, fairer test", "about 3", per100(fair["false_positive_share"]), "simulations.py", "scoring.rules[u_only | fairer test 95%]"),
    ("Share of flags that are right (PPV), one-year test", "37%", pct(one["ppv"]), "simulations.py", "scoring.rules[...].ppv"),
    ("PPV, fairer test", "66%", pct(fair["ppv"]), "simulations.py", "scoring.rules[...].ppv"),
    ("Fail rate for a hospital 1 point under target", "46%", pct(R["fail_1pt_under"]["mean_over_hospitals"]), "real_data_tests.py", "fail_1pt_under.mean_over_hospitals"),
    ("Over target next year, if over this year", "33%", pct(R["repeat"]["over_next_given_over"]), "real_data_tests.py", "repeat.over_next_given_over"),
    ("Over target next year, if not over this year", "51%", pct(R["repeat"]["over_next_given_not"]), "real_data_tests.py", "repeat.over_next_given_not"),
    ("Over-target hospital-years with a following year", "831", str(R["repeat"]["n_over"]), "real_data_tests.py", "repeat.n_over"),
    ("Consecutive-year pairs", "1,947", f"{R['repeat']['n_pairs']:,}", "real_data_tests.py", "repeat.n_pairs"),
    ("Year-to-year correlation of revenue per adjusted stay (levels)", "0.94", f"{R['level_correlation']['r']:.2f}", "real_data_tests.py", "level_correlation.r"),
    ("Hospital-years flagged, fairer test", "8%", pct(R["flag_rates"]["comb"]["share"]), "real_data_tests.py", "flag_rates.comb"),
    ("Persistent overspenders (>1 pt/yr over) caught, fairer test", "37 of 40",
     f"{bt['over_by_1pt']['fairer_caught']} of {bt['over_by_1pt']['hospitals']}", "real_data_tests.py", "exhibit1_backtest.over_by_1pt"),
    ("  with the pandemic years set aside", "23 of 40",
     f"{bt['over_by_1pt']['fairer_caught_excl_pandemic']} of {bt['over_by_1pt']['hospitals']}", "real_data_tests.py", "exhibit1_backtest.over_by_1pt"),
    ("Hospitals >2 pts/yr over caught, fairer test", "26 of 29",
     f"{bt['over_by_2pt']['fairer_caught']} of {bt['over_by_2pt']['hospitals']}", "real_data_tests.py", "exhibit1_backtest.over_by_2pt"),
    ("True overspenders caught in a single year (of ~29 per 100), one-year test", "16",
     per100(one["true_positive_share"]), "simulations.py", "scoring.rules[...].true_positive_share"),
    ("  fairer test", "6", per100(fair["true_positive_share"]), "simulations.py", "scoring.rules[...].true_positive_share"),
    ("  true overspenders per 100", "29", per100(one["share_truly_over"]), "simulations.py", "scoring.rules[...].share_truly_over"),
    ("95% band needed by the largest fifth of hospitals", "11 points", f"{round(R['noise_by_size'][-1]['band_95_pts'])} points", "real_data_tests.py", "noise_by_size[4]"),
]
ex1 = [("More than 1 point a year over target", "40", "100%", "93%"), ("0-1 point over", "27", "100%", "63%"),
       ("0-1 point under", "48", "100%", "31%"), ("More than 1 point under", "166", "98%", "26%")]
for (lab, n, d, f), t in zip(ex1, bt["table"]):
    rows.append((f"Exhibit 1: {lab} (hospitals / one-year / fairer)", f"{n} / {d} / {f}",
                 f"{t['Hospitals']} / {pct(t['OHCA proposed (flagged at least once)'])} / {pct(t['Fairer test (flagged at least once)'])}",
                 "real_data_tests.py", "output/exhibit1_backtest.csv"))

with open(OUT / "exhibit2_repeat.csv") as fh:
    ex2 = list(csv.DictReader(fh))
e2 = R["exhibit2_repeat"]
rows.append(("Exhibit 2: consecutive-year pairs / hospitals", "1,947 / 295", f"{e2['pairs']:,} / {e2['hospitals']}", "real_data_tests.py", "output/exhibit2_repeat.csv"))
for r, (essay_n, essay_s, essay_x) in zip(ex2, (("831", "33%", "31%"), ("1,116", "51%", "49%"))):
    rows.append((f"Exhibit 2: {r['This year']} (years / followed by a year over / pandemic years excluded)", f"{essay_n} / {essay_s} / {essay_x}",
                 f"{int(r['Years']):,} / {pct(float(r['Share followed by a year over the target']))} / {pct(float(r['Share, pandemic years excluded']))}",
                 "real_data_tests.py", "output/exhibit2_repeat.csv"))

with open(OUT / "supplementary_simulated_100_hospitals.csv") as fh:
    sup = list(csv.DictReader(fh))
for r in sup:
    rows.append((f"Supplementary table: {r['Test']} (wrongly flagged / caught / PPV)",
                 "28 / 16 / 37%" if r["Test"].startswith("OHCA") else "about 3 / 6 / 66%",
                 f"{half_up(float(r['Wrongly flagged (per 100)']))} / {half_up(float(r['True overspenders caught (per 100)']))} / {pct(float(r['Share of flags that are right (PPV)']))}",
                 "simulations.py", "output/supplementary_simulated_100_hospitals.csv"))

def same(a, b):
    return a.replace("about ", "").replace(",", "") == b.replace(",", "")


fails = 0
lines = ["| Essay number | Essay | Reproduced | Match | Script | Output |", "|---|---|---|---|---|---|"]
for lab, essay, got, script, key in rows:
    ok = same(essay, got)
    fails += not ok
    lines.append(f"| {lab} | {essay} | {got} | {'yes' if ok else 'NO'} | `scripts/{script}` | `{key}` |")
(OUT / "essay_numbers.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
print(f"\n{len(rows) - fails} of {len(rows)} essay numbers reproduce.")
sys.exit(1 if fails else 0)
