#!/bin/zsh
# One step of the pipeline for one job:  ./run.sh JOB STEP [arguments]     (steps in order: README.md)
# read.py needs Ketab OCR and Python 3.12; the rest needs only Pillow, numpy, opencv and pypdfium2. PY and PY_KETAB name
# the two Pythons; by default they are this folder's own .venv and .venv-ketab.
set -e
here="${0:A:h}"
export JOB="$1" HF_HOME="${HF_HOME:-$here/.hf}"
step="$2"
if [[ -z "$step" || ! -f "$here/pipeline/$step.py" ]]; then
  echo "usage: ./run.sh JOB STEP [arguments]"; echo "steps: find fetch scan read stops batches witness check apply suspects look gaps tidy heads oov sample draft epub export"; exit 1
fi
shift 2
py="${PY:-$here/.venv/bin/python}"
[[ "$step" == read ]] && py="${PY_KETAB:-$here/.venv-ketab/bin/python}"
exec "$py" "$here/pipeline/$step.py" "$@"
