#!/usr/bin/env bash
# From the root of the project, with an activated Python 3.12 environment.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
workers=${WORKERS:-1}
mkdir -p runs tables-rebuilt
case "$1" in
  main)
    python matched/run_series.py stamp
    python matched/control.py train "$workers" runs
    python matched/run_series.py seal
    export MIPT_LOCK=$(sha256sum runs/selection.json | cut -d' ' -f1)
    python matched/audit.py runs --train-only
    python matched/control.py test "$workers" runs
    python matched/control.py reverse "$workers" runs
    python matched/analysis.py runs tables-rebuilt
    ;;
  sensor)
    export MIPT_LOCK=$(sha256sum runs/selection.json | cut -d' ' -f1)
    python matched/sensor.py 0 1 runs
    ;;
  routes)
    test "$#" -eq 3 || { echo 'Supply the absolute paths of llama-server and the GGUF file.' >&2;exit 1; }
    python matched/routes.py sample "$2" "$3" "$workers" runs
    python matched/routes.py seal runs
    export ROUTES_LOCK=$(sha256sum runs/routes-lock.json | cut -d' ' -f1)
    python matched/routes.py test 0 1 runs
    ;;
  report)
    python matched/diagnostics.py runs runs tables-rebuilt
    ;;
  *) echo 'Expected main, sensor, routes, or report.' >&2; exit 1 ;;
esac

