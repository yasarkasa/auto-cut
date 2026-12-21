#!/bin/bash
# Run inside the repository root, after B2, with the local environment in docs/DEV-DE.md.
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
export NUMBA_CACHE_DIR="$PWD/.venv/numba" HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=3 VECLIB_MAXIMUM_THREADS=4
mkdir -p results/dev
case ${1:-all} in
  all|ssl|train) ;;
  *) echo "usage: bash scripts/run_dev.sh [all|ssl|train]" >&2; exit 2 ;;
esac
if [[ ${1:-all} == all ]]; then
  python3 scripts/dev_data.py
  for stage in text_lex audio_pros text_bert; do
    python3 scripts/features.py "$stage" > "results/data/$stage.log" 2>&1
  done
fi
if [[ ${1:-all} == all || ${1:-} == ssl ]]; then
  python3 scripts/features.py audio_ssl > results/data/audio_ssl.log 2>&1
fi
python3 scripts/features.py check
export PYTHONPATH="$PWD/.venv/train-packages"
python3 -c 'import numpy; assert numpy.__version__ == "2.3.5"'
python3 -W error::RuntimeWarning scripts/verify_de.py > results/dev/unit_tests.log 2>&1
python3 -W error::RuntimeWarning scripts/train_eval.py > results/dev/train.log 2>&1
python3 scripts/verify_de.py --predictions
python3 scripts/score_dev.py

