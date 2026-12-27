#!/usr/bin/env bash
# Run from the root of the unpacked project in an activated simulation environment.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 OMP_NUM_THREADS=1
out=$1
n=$2
mkdir -p "$out"
export PLUG_SIG=$(python -B transfer/series.py stamp)
test "$PLUG_SIG" = b7a5ce7f34a569ca56ecda47758d8da6a91bca309541f47faeadbfaad180125a
function stage {
    step=$1
    declare -a jobs=()
    date -u
    echo "$step"
    for ((j=0;j<n;j++)); do
        if test "$step" = repeat && test "$j" -ge 4; then break; fi
        python -Bu transfer/series.py "$step" "$j" "$n" "$out" > "$out/$step-$j.log" 2>&1 &
        jobs+=($!)
        sleep 1
    done
    local failed=0
    for pid in "${jobs[@]}"; do wait "$pid" || failed=1; done
    test "$failed" -eq 0
}
echo "$PLUG_SIG"
stage train
python -B transfer/series.py seal "$out" |tee "$out/selection.txt"
export PLUG_LOCK=$(cat "$out/selection.txt")
test -n "$PLUG_LOCK"
stage test
stage repeat
date -u
python - "$out" <<'PY'
from pathlib import Path
from zipfile import ZipFile
import sys,hashlib
out=Path(sys.argv[1])
dest=out/'observations.zip'
with ZipFile(dest,'w') as z:
    for p in sorted(out.glob('*.json.gz'))+[out/'locked.json']:z.write(p,p.name)
print(hashlib.sha256(dest.read_bytes()).hexdigest())
PY
echo COMPLETE

