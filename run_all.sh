#!/bin/sh
# Reproduce every essay number from the public files in data/raw/. Run from the repo root.
set -e
PY=${PY:-.venv/bin/python}
"$PY" -I scripts/real_data_tests.py > output/real_data_tests.log
"$PY" -I scripts/simulations.py > output/simulations.log
"$PY" -I scripts/make_exhibit2.py
"$PY" -I scripts/penalty_dollars.py > output/penalty_dollars.log
"$PY" -I scripts/check_essay_numbers.py
