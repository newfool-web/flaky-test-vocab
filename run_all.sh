#!/usr/bin/env bash
# Reproduce every number and figure in results/ (about 15 minutes on a laptop CPU).
# data/processed/ is committed, so the experiments run without fetching anything.
# To rebuild the data from the upstream repositories first:  bash run_all.sh --rebuild-data
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = "--rebuild-data" ]; then
  bash scripts/fetch_sources.sh
  python scripts/build_datasets.py
fi
python -m pytest -q tests
python experiments/e1_replication.py
python experiments/e2_generalisation.py
python experiments/e3_rare_failure.py
python experiments/e4_root_cause.py
python experiments/make_figures.py
