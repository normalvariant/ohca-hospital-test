| Essay number | Essay | Reproduced | Match | Script | Output |
|---|---|---|---|---|---|
| Hospitals flagged at least once, one-year test | 291 of 295 | 291 of 295 | yes | `scripts/real_data_tests.py` | `hospitals_flagged_at_least_once.draft` |
| Hospital-years flagged, one-year test | 969 of 2,255 | 969 of 2,255 | yes | `scripts/real_data_tests.py` | `flag_rates.draft` |
|   as a share | 43% | 43% | yes | `scripts/real_data_tests.py` | `flag_rates.draft.share` |
|   excluding the pandemic years | 39% | 39% | yes | `scripts/real_data_tests.py` | `flag_rates_excl_pandemic_years.draft` |
| Wrongly flagged per 100 hospitals in a year, one-year test | 28 | 28 | yes | `scripts/simulations.py` | `scoring.rules[u_only | one-year test]` |
| Wrongly flagged per 100, fairer test | about 3 | 3 | yes | `scripts/simulations.py` | `scoring.rules[u_only | fairer test 95%]` |
| Share of flags that are right (PPV), one-year test | 37% | 37% | yes | `scripts/simulations.py` | `scoring.rules[...].ppv` |
| PPV, fairer test | 66% | 66% | yes | `scripts/simulations.py` | `scoring.rules[...].ppv` |
| Fail rate for a hospital 1 point under target | 46% | 46% | yes | `scripts/real_data_tests.py` | `fail_1pt_under.mean_over_hospitals` |
| Over target next year, if over this year | 33% | 33% | yes | `scripts/real_data_tests.py` | `repeat.over_next_given_over` |
| Over target next year, if not over this year | 51% | 51% | yes | `scripts/real_data_tests.py` | `repeat.over_next_given_not` |
| Over-target hospital-years with a following year | 830 | 830 | yes | `scripts/real_data_tests.py` | `repeat.n_over` |
| Consecutive-year pairs | 1,947 | 1,947 | yes | `scripts/real_data_tests.py` | `repeat.n_pairs` |
| Year-to-year correlation of revenue per adjusted stay (levels) | 0.94 | 0.94 | yes | `scripts/real_data_tests.py` | `level_correlation.r` |
| Hospital-years flagged, fairer test | 8% | 8% | yes | `scripts/real_data_tests.py` | `flag_rates.comb` |
| Persistent overspenders (>1 pt/yr over) caught, fairer test | 36 of 39 | 36 of 39 | yes | `scripts/real_data_tests.py` | `exhibit1_backtest.over_by_1pt` |
|   with the pandemic years set aside | 23 of 39 | 23 of 39 | yes | `scripts/real_data_tests.py` | `exhibit1_backtest.over_by_1pt` |
| Hospitals >2 pts/yr over caught, fairer test | 25 of 28 | 25 of 28 | yes | `scripts/real_data_tests.py` | `exhibit1_backtest.over_by_2pt` |
| True overspenders caught in a single year (of ~29 per 100), one-year test | 16 | 16 | yes | `scripts/simulations.py` | `scoring.rules[...].true_positive_share` |
|   fairer test | 6 | 6 | yes | `scripts/simulations.py` | `scoring.rules[...].true_positive_share` |
|   true overspenders per 100 | 29 | 29 | yes | `scripts/simulations.py` | `scoring.rules[...].share_truly_over` |
| 95% band needed by the largest fifth of hospitals | 11 points | 11 points | yes | `scripts/real_data_tests.py` | `noise_by_size[4]` |
| Exhibit 1: More than 1 point a year over target (hospitals / one-year / fairer) | 39 / 100% / 92% | 39 / 100% / 92% | yes | `scripts/real_data_tests.py` | `output/exhibit1_backtest.csv` |
| Exhibit 1: 0-1 point over (hospitals / one-year / fairer) | 28 / 100% / 64% | 28 / 100% / 64% | yes | `scripts/real_data_tests.py` | `output/exhibit1_backtest.csv` |
| Exhibit 1: 0-1 point under (hospitals / one-year / fairer) | 48 / 100% / 31% | 48 / 100% / 31% | yes | `scripts/real_data_tests.py` | `output/exhibit1_backtest.csv` |
| Exhibit 1: More than 1 point under (hospitals / one-year / fairer) | 166 / 98% / 26% | 166 / 98% / 26% | yes | `scripts/real_data_tests.py` | `output/exhibit1_backtest.csv` |
| Exhibit 2: consecutive-year pairs / hospitals | 1,947 / 295 | 1,947 / 295 | yes | `scripts/real_data_tests.py` | `output/exhibit2_repeat.csv` |
| Exhibit 2: Over the target (years / followed by a year over / pandemic years excluded) | 830 / 33% / 31% | 830 / 33% / 31% | yes | `scripts/real_data_tests.py` | `output/exhibit2_repeat.csv` |
| Exhibit 2: Not over the target (years / followed by a year over / pandemic years excluded) | 1,117 / 51% / 49% | 1,117 / 51% / 49% | yes | `scripts/real_data_tests.py` | `output/exhibit2_repeat.csv` |
| Supplementary table: OHCA proposed one-year test (wrongly flagged / caught / PPV) | 28 / 16 / 37% | 28 / 16 / 37% | yes | `scripts/simulations.py` | `output/supplementary_simulated_100_hospitals.csv` |
| Supplementary table: Fairer test (95% band or 3-year check) (wrongly flagged / caught / PPV) | about 3 / 6 / 66% | 3 / 6 / 66% | yes | `scripts/simulations.py` | `output/supplementary_simulated_100_hospitals.csv` |
