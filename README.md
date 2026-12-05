# OHCA hospital spending-growth test: public-data replication

This repository reproduces the numbers in an essay on California's Office of Health Care Affordability (OHCA) hospital spending-growth test. Using public HCAI annual hospital disclosure reports for FY2016-17 to FY2024-25, it builds an all-payer stand-in for OHCA's growth measure: net patient revenue per case-mix-adjusted, outpatient-adjusted discharge. It then splits each hospital's year-to-year growth into a persistent trend and level noise that reverses the next year.

With that split it compares two tests:

- **OHCA's proposed one-year test.** A hospital fails any year its growth exceeds the 3.5% target. OHCA has given its seven high-cost hospitals lower targets, starting at 1.8% in 2026. This backtest applies the more lenient 3.5% to every hospital, including those seven, so it understates how often the proposed test would flag them.
- **A fairer test.** It flags a year only when growth beats the target by more than 1.645 × √2 × the hospital's own level noise (one-sided 95%), or when three-year cumulative growth does.

Both tests are applied to real history, and both are scored against simulated hospitals whose true trend is known.

## Data

All inputs are public and included under `data/raw/`. SHA-256 checksums are in `data/SHA256SUMS`.

| Folder | Files | Source |
|---|---|---|
| `hcai_annual_selected/` | `hadr-*.xls(x)`, FY2016-17 to FY2024-25 | HCAI Hospital Annual Financial Disclosure Report, selected data: <https://data.chhs.ca.gov/dataset/ea0c8ca9-023e-46a3-b95b-b9d4ab8ec195> (direct links in `scripts/download_data.py`) |
| `hcai_case_mix/` | `casemixindex_1996_2025.xlsx` | HCAI Case Mix Index: <https://data.chhs.ca.gov/dataset/case-mix-index> |
| `ohca_hospital_cost/` | `Hospital-Cost-Data-Updated-June-2025.csv` | OHCA Hospital Cost Data (updated June 2025), the hospital-level file behind OHCA's high-cost hospital work: commercial inpatient net patient revenue per case-mix-adjusted discharge, 2019 to 2023: <https://hcai.ca.gov/document/ohca-hospital-cost-data-set/>. Downloaded 5 December 2026; included unchanged except for the file name (the browser had added "-1"). Used only by `scripts/ohca_comparison.py`. |
| `dhcs_hqaf/` | HQAF VII and VIII fee and payment models | DHCS Hospital Quality Assurance Fee program: <https://www.dhcs.ca.gov/providers-partners/hospital-quality-assurance-fee-program-hqaf/> |

The HQAF files are used for one thing only: the public-hospital type. That type puts two district-run nonprofits into the "public: county/state" pooling group when each hospital's noise is pooled.

To fetch the HCAI files again and check them against the checksums, run `.venv/bin/python -I scripts/download_data.py --force`. The case-mix and HQAF files have no stable direct link, so the script names the page to download each one from by hand. As of November 2026 the CHHS portal refuses scripted downloads (HTTP 403), so the script may fail. If it does, download each file in a browser from the links in `scripts/download_data.py` and run the script without `--force` to check the checksums. All nine HCAI files downloaded this way matched `data/SHA256SUMS` on 27 November 2026.

### Policy sources

- OHCA home page: <https://hcai.ca.gov/affordability/ohca/>
- OHCA statutes and regulations, including the statewide spending target and its enforcement: <https://hcai.ca.gov/about/laws-regulations/#health-care-affordability>
- OHCA hospital measurement methodology (April 2026), the payer-by-payer inpatient and outpatient measure: <https://hcai.ca.gov/document/hospital-measurement-methodology-april-2026/>
- OHCA brief, Examining Hospital Inpatient and Outpatient Spending in California, 2022-2023: <https://hcai.ca.gov/document/examining-hospital-inpatient-and-outpatient-spending-in-california-2022-2023/>
- OHCA draft Spending Target Performance Measurement Manual (dated 10/8/2026), which sets out how performance against the target is measured: <https://hcai.ca.gov/document/draft-text-of-spending-target-performance-measurement-manual-dated-10-8-2026/>

## Requirements

- Python 3.12
- The packages in `requirements.txt`: numpy 2.5.5, pandas 3.1.1, scipy 1.18.1, openpyxl 3.1.5, xlrd 2.0.2

## Reproduce

From a clean checkout:

```bash
git clone https://github.com/normalvariant/ohca-hospital-test.git
cd ohca-hospital-test
python3.12 -m venv .venv
.venv/bin/python -I -m pip install -r requirements.txt
./run_all.sh
```

The whole run takes about 15 seconds. No network access is needed, because the inputs are in `data/raw/`.

`run_all.sh` runs four steps:

1. `scripts/real_data_tests.py` applies both tests to real history (about 10 seconds).
2. `scripts/simulations.py` runs the simulation scoring (about 3 seconds).
3. `scripts/make_exhibit2.py` draws Exhibit 2.
4. `scripts/check_essay_numbers.py` compares every essay number with the outputs, writes `output/essay_numbers.md`, and exits non-zero if any number does not reproduce.

All randomness comes from `numpy.random.default_rng(20261126)`.

### Expected outputs

A successful run ends with `31 of 31 essay numbers reproduce.` and exits 0. It rewrites these files under `output/`, and each should be byte-identical to the committed copy, so `git status` shows no changes afterwards:

| File | Contents |
|---|---|
| `real_data_results.json` | Results of both tests on real history: flag rates, repeat rates, backtest, level correlation |
| `simulation_results.json` | Simulation scoring: false-positive share, true-positive share and PPV for each test |
| `exhibit1_backtest.csv` | Exhibit 1, the backtest by long-run trend |
| `exhibit2_repeat.csv`, `exhibit2_repeat.svg` | Exhibit 2, the repeat-rate data and chart |
| `noise_by_size.csv` | Level noise and the band it implies, by hospital size fifth |
| `supplementary_simulated_100_hospitals.csv` | Supplementary table of 100 simulated hospitals |
| `penalty_dollars.json`, `penalty_dollars_by_year.csv` | Companion page: statewide dollars over the target in flagged hospital-years, and the most OHCA could fine at 125% |
| `ohca_comparison.json` | Companion page: the all-payer stand-in against OHCA's own commercial inpatient numbers (hospital by hospital) and against a payer split of the same HCAI reports |
| `essay_numbers.md` | The checker's table of every essay number, the reproduced value and whether it matches |

Two logs, `real_data_tests.log` and `simulations.log`, are also written there and are not tracked.

### Scripts

| Script | Does |
|---|---|
| `scripts/panel.py` | Reads the HCAI files and builds the measure. Sample: general acute hospitals, not Kaiser, full-year reports, net patient revenue > 0, giving 314 hospitals and 2,613 hospital-years. Also builds the ownership groups. |
| `scripts/noise_model.py` | Computes year-demeaned, winsorised log growth (2,277 observations, 310 hospitals) and the noise decomposition. It shrinks each hospital's variance toward its ownership group × bed-size pool, giving 295 study hospitals, and sets σ<sub>u</sub>² = 0.90 × shrunk variance ÷ 2. It also derives the trend distribution: median 1.87%, SD 2.89 points. |
| `scripts/real_data_tests.py` | Applies both tests to every hospital-year. Also computes the repeat rates, the Exhibit 1 backtest, noise by size and level persistence. |
| `scripts/simulations.py` | Scores the tests against simulated truth: 277 hospitals with baseline cost and Medi-Cal data, 4,000 draws. Builds the supplementary table of 100 simulated hospitals. |
| `scripts/make_exhibit2.py` | Draws Exhibit 2 as a horizontal bar chart (`output/exhibit2_repeat.svg`) from `output/exhibit2_repeat.csv`. Standard library only. |
| `scripts/penalty_dollars.py` | For the companion page: estimates OHCA's penalty base (spending above what the target allows) for every flagged hospital-year under both tests, and the most OHCA could fine at the top of its 0-125% penalty range. Writes statewide totals only. |
| `scripts/ohca_comparison.py` | For the companion page: matches OHCA's Hospital Cost Data file (commercial inpatient revenue per case-mix-adjusted discharge, 2019-2023; `data/raw/ohca_hospital_cost/`) to the panel by hospital name and compares growth, bounce, bounce-back and flag rates with the all-payer stand-in. Also splits the stand-in by payer (commercial, Medicare, Medi-Cal). Run it separately: `python scripts/ohca_comparison.py`. |
| `scripts/check_essay_numbers.py` | Checks the essay's numbers against the outputs. |

## How the all-payer stand-in compares with payer-specific numbers

OHCA measures each payer separately (commercial, Medicare, Medi-Cal) and inpatient and outpatient separately. Its case-mix and outpatient-intensity inputs come from restricted data, so this repository uses an all-payer stand-in. `scripts/ohca_comparison.py` (output `output/ohca_comparison.json`) checks how much that matters.

Against OHCA's own hospital-level file (commercial inpatient revenue per case-mix-adjusted discharge), matched by name to 292 hospitals and 1,050 year-to-year changes:

| | OHCA commercial inpatient | All-payer stand-in, same rows |
|---|---|---|
| Typical within-hospital bounce (median SD of year-demeaned growth) | 21.9 points | 9.4 points |
| Bounce-back (lag-1 correlation of year-demeaned growth) | −0.31 | −0.44 |
| Hospital-years above 3.5% | 44.4% | 44.3% |
| Hospitals above 3.5% at least once (4 changes each at most) | 92.5% | 91.1% |

Year-to-year growth on the two measures is nearly uncorrelated (r = 0.08), and they agree on which hospital-years exceed 3.5% 56% of the time.

A payer split of the same public HCAI reports gives the same picture: the median within-hospital bounce is 10.3 points all-payer, against 21.3 (commercial), 16.0 (Medicare) and 24.6 (Medi-Cal), and 22 to 28 points for outpatient revenue per visit by payer (no intensity adjustment). Every series shows the same bounce-back, and the one-year test flags 43% to 55% of hospital-years on each.

## Essay numbers and where they come from

The scripts in this table are under `scripts/`, and the output files are under `output/`.

| Essay number | Reproduced | Script | Output |
|---|---|---|---|
| 291 of 295 hospitals flagged at least once by the one-year test | 291 of 295 | `real_data_tests.py` | `real_data_results.json` → `hospitals_flagged_at_least_once.draft` |
| 969 of 2,255 hospital-years flagged (43%) | 969 of 2,255 (43.0%) | `real_data_tests.py` | `flag_rates.draft` |
| 39% excluding the pandemic years | 556 of 1,412 (39.4%) | `real_data_tests.py` | `flag_rates_excl_pandemic_years.draft` |
| 28 of 100 not-over hospitals wrongly flagged in a year (fairer test: about 3) | 27.7 / 2.9 | `simulations.py` | `simulation_results.json` → `scoring.rules["u_only \| …"].false_positive_share` |
| 37% of one-year flags are right (fairer test: 66%) | 0.370 / 0.659 | `simulations.py` | `scoring.rules[…].ppv` |
| 46% fail rate for a hospital 1 point under target | 46.2% (45% on non-pandemic years) | `real_data_tests.py` | `fail_1pt_under` |
| 33% vs 51% over target again next year | 33.3% vs 51.1% | `real_data_tests.py` | `repeat` |
| 830 over-target years, 1,947 consecutive-year pairs | 830; 1,947 | `real_data_tests.py` | `repeat.n_over`, `repeat.n_pairs` |
| r = 0.94, year-to-year, for the level of revenue per adjusted stay | 0.939 | `real_data_tests.py` | `level_correlation.r` |
| Fairer test flags 8% of hospital-years | 188 of 2,255 (8.3%) | `real_data_tests.py` | `flag_rates.comb` |
| Fairer test catches 36 of 39 persistent overspenders (23 of 39 with the pandemic years set aside) | 36 of 39; 23 of 39 | `real_data_tests.py` | `exhibit1_backtest.over_by_1pt` |
| Fairer test catches 25 of 28 hospitals more than 2 points over | 25 of 28 | `real_data_tests.py` | `exhibit1_backtest.over_by_2pt` |
| True overspenders caught in a single year: fairer test 6, one-year test 16 (of about 29) | 5.5 / 16.3 of 28.6 | `simulations.py` | `scoring.rules[…].true_positive_share` |
| An 11-point band would be needed for the largest fifth of hospitals | 11.0 points | `real_data_tests.py` | `noise_by_size.csv`, last row |
| Exhibit 1, the backtest by long-run trend: rows of 39 / 28 / 48 / 166 hospitals, flagged at least once 100 / 100 / 100 / 98% by the one-year test vs 92 / 64 / 31 / 26% by the fairer test | identical | `real_data_tests.py` | `exhibit1_backtest.csv` |
| Exhibit 2, "A year over the target is less likely than other years to be followed by another": of 1,947 consecutive-year pairs at 295 hospitals, 33% of the 830 over-target years were followed by another year over, vs 51% of years not over (31% vs 49% with the pandemic years excluded) | identical | `real_data_tests.py`, `make_exhibit2.py` | `exhibit2_repeat.csv`, `exhibit2_repeat.svg` |
| Supplementary table (not an exhibit), 100 simulated hospitals in a year: wrongly flagged, caught and PPV for each test | 28 / 16 / 37% vs 3 / 6 / 66% | `simulations.py` | `supplementary_simulated_100_hospitals.csv` |

`output/essay_numbers.md` is the checker's full table: 31 of 31 numbers reproduce.

## Companion page numbers: penalty dollars

`scripts/penalty_dollars.py` produces the dollar figures on the essay's companion page. OHCA's Board voted in August 2026 for penalties of 0% to 125% of the "initially commensurate amount", the difference between what an entity spent and what it would have spent had it met the target (Board presentation: <https://hcai.ca.gov/document/august-2026-ohca-board-meeting-presentation/>; the regulation was still a draft as of November 2026). The script estimates that amount for each flagged hospital-year from the HCAI reports: one year above target growth for a one-year flag or a noise-band flag, and three years above target growth for a three-year-window flag.

| Page number | Reproduced | Output |
|---|---|---|
| As proposed: the most OHCA could fine, $35 billion across 969 flagged hospital-years, about $4.3 billion a year | $34.6 billion; 969; $4.3 billion | `penalty_dollars.json` → `one_year_test` |
| Fairer test: the most OHCA could fine, $20 billion across 188 flagged hospital-years, about $2.4 billion a year | $19.5 billion; 188; $2.4 billion | `penalty_dollars.json` → `fairer_test` |
| Amounts over the target before the 125%: $27.7 billion as proposed, $15.6 billion under the fairer test | $27.7 billion; $15.6 billion | `base_usd_billions` |

These are all-payer estimates for past years, not OHCA's per-payer figures or findings about any hospital. A fine requires a hospital to miss an approved performance improvement plan as well as the target, so most flagged years would never reach one.

## Definitions

- **Pandemic years.** Growth ending in FY2019-20, FY2020-21 or FY2021-22.
- **Excluding the pandemic years, for the fairer test.** No pandemic year can be flagged, and neither can any three-year window that touches one. On that basis the fairer test flags 47 of the 1,412 non-pandemic hospital-years (3.3%) and 38 hospitals.
- **"Over target" in the repeat comparison.** Growth is rounded to 0.1 point, as it was charted. Without rounding there are 834 over-target years, and the rates are 33% and 51% either way.
- **Exhibit 1 trend.** Annualised log growth from a hospital's first to last year, for the 281 hospitals with seven or more years of data. Its own noise is about 1.4 points.

## Known limits

- **All-payer stand-in.** OHCA measures growth per payer type, by market, and weights inpatient and outpatient care separately. This repository uses all-payer net patient revenue per case-mix-adjusted, outpatient-adjusted discharge from the HCAI annual reports, so results could differ in either direction. Each payer type alone is noisier.
- **Pandemic years included.** The headline figures include FY2019-20 to FY2021-22. Pandemic-excluded figures are reported alongside them.
- **Projections, not OHCA findings.** "Would fail" counts project OHCA's proposed one-year test onto past data.
- **Simulation assumptions.** The simulations assume normally distributed noise and a normal distribution of true trends.
- **Random-number stream.** The simulations use seed 20261126 on a stream that runs only these analyses. Simulated rates can therefore differ from the original analysis run in the third decimal place. Every rounded figure above reproduces.
- **Kaiser excluded.** Kaiser hospitals are left out, because OHCA measures Kaiser as an integrated system.

## Disclosure

The author works for a California health system that owns hospitals, so OHCA's rules apply to that employer. Like most California hospital systems, it belongs to the California Hospital Association (CHA). The author is not on its government relations team, and this work doesn't speak for it. The analysis uses only public data and was done independently.

CHA's October 2026 comment letter on the enforcement rules ([OHCA public comment file](https://hcai.ca.gov/document/spending-target-enforcement-regulations-public-comment/), Attachment 6) also asks OHCA to validate its measurement statistically and to measure over several years where one year isn't reliable. That is the only point where this work overlaps with it. This repository takes no position on CHA's other requests: all-payer measurement, more allowances for justified growth, and limits on penalties.

## License

- **Code** (`scripts/`, `run_all.sh`): MIT. See `LICENSE`.
- **Documentation and results** (this README, everything in `output/`, and the essay text): Creative Commons Attribution 4.0 International (CC BY 4.0). See `LICENSE-CC-BY-4.0.txt` or <https://creativecommons.org/licenses/by/4.0/>.
- **Raw data** (`data/raw/`): these files are published by the California Department of Health Care Access and Information (HCAI) and the Department of Health Care Services (DHCS). They are included unchanged for reproducibility and remain under their publishers' terms. Neither license above applies to them.
