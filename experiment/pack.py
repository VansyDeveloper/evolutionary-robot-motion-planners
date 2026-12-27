"""Store the raw, already compressed checkpoints in a single portable archive."""
import argparse
import zipfile
from pathlib import Path


def build(base,output):
    dev=sorted((base/'dev').glob('*.json.gz'))
    records=sorted((base/'runs').glob('*.json.gz'))
    if len(dev)!=384 or len(records)!=720:raise ValueError((len(dev),len(records)))
    with zipfile.ZipFile(output,'x') as z:
        for path in [*dev,*records,base/'runs'/'locked.json']:
            x=zipfile.ZipInfo(path.relative_to(base).as_posix(),(2026,12,17,0,0,0))
            x.create_system=3
            x.external_attr=0o100644<<16
            z.writestr(x,path.read_bytes())
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        print(len(z.namelist()),output.stat().st_size)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--base',type=Path,default=Path('.'))
    a.add_argument('--output',type=Path,default=Path('evidence.zip'))
    build(**vars(a.parse_args()))
