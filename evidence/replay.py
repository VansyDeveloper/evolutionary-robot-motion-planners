"""Audit the initial and transport experiments from their archived observations.
Supply a fresh destination for the unpacked initial study and reconstructed tables.
Run with Python assertions enabled. The transport observations stay compressed.
"""
from pathlib import Path
import json,gzip,zipfile,subprocess,os,sys,math
E=Path(__file__).resolve().parent
def data(p):return json.loads(p.read_bytes())
def compare(a,b):
    if isinstance(a,dict):
        assert set(a)==set(b),(set(a)^set(b))
        for k in a:compare(a[k],b[k])
    elif isinstance(a,list):
        for x,y in zip(a,b,strict=True):compare(x,y)
    elif isinstance(a,float):assert math.isclose(a,b,abs_tol=1e-10,rel_tol=1e-10),(a,b)
    else:assert a==b,(a,b)
def initial(dest):
    with zipfile.ZipFile(E/'initial.zip') as z:
        assert len(z.namelist())==len(set(z.namelist()))
        for entry in z.namelist():
            assert (dest/entry).resolve().is_relative_to(dest) and '.git' not in Path(entry).parts
        z.extractall(dest)
    saved=data(dest/'holdout/summary.json')
    for args in [['analyze.py'],['audit_results.py'],['audit_extra.py'],['holdout.py','summary']]:
        p=subprocess.run([sys.executable,'-B',*args],cwd=dest,capture_output=True,text=True)
        if p.returncode:raise RuntimeError(p.stderr)
    for f in ['audit.json','extra.json']:
        compare(data(E/f),data(dest/'results'/f))
    compare(data(E/'initial-results.json'),data(dest/'results/summary.json'))
    compare(data(E/'summary.json'),saved)
    compare(saved,data(dest/'holdout/summary.json'))
    assert saved['episodes']==1920
    for t in ('stack','pyramid'):
        for ext in ('json','mp4'):
            f=t+'-success.'+ext
            assert (E/f).read_bytes()==(dest/'videos'/f).read_bytes()
    print('Initial study, supplementary scenes, feedback and six recordings verified.',flush=True)
def transport(dest):
    os.chdir(E.parent/'study')
    sys.path.insert(0,str(Path.cwd()))
    import audit, analyze
    print('Route selection on three tasks (Adaptive, Uniform, Guided and Paired)',flush=True)
    orig=audit.read
    with zipfile.ZipFile(E/'transport.zip') as z:
        seen=set()
        def fetch(path):
            f=Path(path)
            if f.parts[0]!='runs':return orig(f)
            k=f.relative_to('runs').as_posix()
            seen.add(k)
            return json.loads(gzip.decompress(z.read(k)))
        audit.read=fetch
        try:analyze.report(out=dest)
        finally:audit.read=orig
        assert seen==set(z.namelist()) and len(seen)==2808
    for f in ['audit.json','results.json']:
        compare(data(E/('route_'+f)),data(dest/f))
    print('Verified all 2,808 route records. Recomputed selections, interventions and estimates match the archive.',flush=True)
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)!=2:raise SystemExit('Usage: python evidence/replay.py FRESH_OUTPUT_DIRECTORY')
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
    dest=Path(sys.argv[1]).resolve()
    dest.mkdir(parents=True,exist_ok=False)
    initial(dest/'initial')
    transport(dest/'transport')

