"""Cross-check on archived decisions, measure throughput outside the study."""
import json,sys,time,gzip,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'study'))
def prep():
    lock=json.loads((root/'experiment/locked.json').read_bytes())
    with zipfile.ZipFile(root/'experiment/evidence.zip') as z:
        for task in ('peg','tool'):
            key=task+'-00'
            rows=json.loads(gzip.decompress(z.read('runs/'+key+'-test.json.gz')))['rows']
            tests=[(lock[key]['chosen'][name]['program'],r) for name in ('uniform','calibrated') for r in rows[name][:12]]
            (root/'matched'/(task+'.json')).write_text(json.dumps(tests))
def probe(task):
    from world import World
    from design import Program,normalized
    tests=json.loads((root/'matched'/(task+'.json')).read_bytes())
    w=World(task)
    out=[]
    try:
        w.reset(8800000)
        shots=w.images()
        assert len(shots)==2
        print('camera',[(a.shape,b.shape,int((b>0).sum())) for a,b in shots])
        assert all(a.shape==(640,640,3) and b.shape==(640,640) and (b>0).sum()>5000 for a,b in shots)
        start=time.monotonic()
        for p,r in tests:
            x=normalized(w.episode(Program(**p),r['seed']))
            out.append(x)
        print(task,len(out),'elapsed',time.monotonic()-start)
        diff={k:sum(r[k]!=x[k] for (_,r),x in zip(tests,out)) for k in out[0]}
        print('differences',diff)
        Path(task+'-replay.json').write_text(json.dumps(out))
        assert not diff['success'] and not diff['vision'] and not diff['steps']
    finally:w.close()
if __name__=='__main__':
    if sys.argv[1]=='prepare':prep()
    else:probe(sys.argv[1])
