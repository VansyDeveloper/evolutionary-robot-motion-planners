#!/usr/bin/env bash
set -euo pipefail
root=$1
out=$2
n=$3
mkdir "$out"
date -u
sha256sum transfer/timing.py
jobs=()
for ((j=0;j<n;j++)); do
    python -Bu transfer/timing.py "$root" "$out" "$j" "$n" >"$out/job-$j.log" 2>&1 &
    jobs+=($!)
    sleep 1
done
for p in "${jobs[@]}";do wait "$p";done
python - "$out" <<'PY'
from pathlib import Path
from zipfile import ZipFile
import sys,hashlib
out=Path(sys.argv[1])
files=sorted(out.glob('zero-*.gz'))
assert len(files)==96
dest=out/'timing.zip'
with ZipFile(dest,'w') as z:
    for p in files:z.write(p,p.name)
print(hashlib.sha256(dest.read_bytes()).hexdigest())
PY
date -u
echo COMPLETE
