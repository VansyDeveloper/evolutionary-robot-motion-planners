"""An independent check of the primary estimates. Only NumPy and the standard library.
No imports from the engine, experiment, audit or primary analysis. Read raw rows first.
"""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
from pathlib import Path
import argparse, gzip, hashlib, json, zipfile
import numpy as np


def audit(source):
    if not __debug__:
        raise RuntimeError('Assertions required')
    arm=['uniform','guided','paired','calibrated']
    counts=np.zeros((3,4),int)
    seed=17122026
    sampler=np.random.default_rng(seed)
    dist=np.zeros((20000,3),float)
    physical=0
    z=zipfile.ZipFile(source)
    assert z.testzip() is None
    lock=z.read('runs/locked.json')
    selections=json.loads(lock)
    assert len(selections)==72
    def load(f):return json.loads(gzip.decompress(z.read('runs/'+f+'.json.gz')))
    def score(rr):
        return [sum(int(v['success']) for v in rr),round(sum(v['progress'] for v in rr),5),
                -sum(v['steps'] for v in rr)]
    for j,t in enumerate(['peg','tool','poke']):
        b=(j+4)*1000000
        test=list(range(b+100000,b+100128))
        successes=np.zeros((24,4,128),np.int16)
        for i in range(24):
            prefix=f'{t}-{i:02}'
            record=load(prefix+'-test')
            again=load(prefix+'-repeat')
            assert selections[prefix]['tag']==record['tag']==again['tag']
            cache=set()
            winners={m:[] for m in arm}
            for g in range(8):
                r=load(f'{prefix}-g{g}')
                assert r['tag']==record['tag'] and r['generation']==g
                lo=b+1000*i
                before=len(cache)
                for m in arm:
                    a=r['methods'][m]
                    if not g:assert a['pop']==r['methods']['uniform']['pop']
                    assert len(a['pop'])==len(a['rows'])==8
                    for p,rows in zip(a['pop'],a['rows'],strict=True):
                        assert [o['seed'] for o in rows]==list(range(lo+10*g,lo+10*g+8))
                        cache.update((json.dumps(p,sort_keys=True),o['seed']) for o in rows)
                    idx=max(range(8),key=lambda u:score(a['rows'][u]))
                    assert idx==a['winner']
                    val=a['val']
                    assert [o['seed'] for o in val]==list(range(lo+500,lo+532))
                    cache.update((json.dumps(a['pop'][idx],sort_keys=True),o['seed']) for o in val)
                    winners[m].append((score(val),g,a['pop'][idx]))
                assert r['physical']==len(cache)-before
            physical+=len(cache)
            for k,m in enumerate(arm):
                top,g,p=max(winners[m],key=lambda x:x[0])
                assert selections[prefix]['chosen'][m]==dict(gen=g,program=p,val=top)
                assert p==record['programs'][m]==again['programs'][m]
                rows=record['rows'][m]
                assert rows==again['rows'][m] and [o['seed'] for o in rows]==test
                for l,o in enumerate(rows):
                    assert 0<o['steps']<=(50 if t=='poke' else 100)
                    if t=='peg':assert o['success']==o['native']
                    if t!='peg' and o['success']:
                        assert o['native'] and o['held'] and o['tool_contact'] and not o['direct']
                    successes[i,k,l]=int(o['success'])
        counts[j]=successes.sum(axis=(0,2))
        # Directly pair on each cell before taking any weighted means.
        trials=sampler.multinomial(24,[1/24]*24,size=20000)
        scenes=sampler.multinomial(128,[1/128]*128,size=20000)
        for m in range(3):
            delta=successes[:,3,:]-successes[:,m,:]
            dist[:,m]+=np.einsum('bi,ij,bj->b',trials,delta,scenes,optimize=True)
    total=3*24*128
    dist/=total
    gaps=counts[:,3].sum()-counts[:,:3].sum(axis=0)
    ci=np.percentile(dist,[2.5/3,100-2.5/3],axis=0)
    out=dict(confirmed=bool(100*int(gaps[0])>=5*total and np.all(ci[0]>0)),
             sha256_selections=hashlib.sha256(lock).hexdigest(),
             physical_search=physical,charged=72*4*768,paired_replays=total*4,
             tasks=['peg','tool','poke'],arms=arm,successes=counts.tolist(),
             denominators=[24*128]*3,per_method=total,
             gains=gaps.tolist(),delta=(gaps/total).tolist(),limits=ci.T.tolist())
    z.close()
    return out


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--src',type=Path,default=Path('evidence.zip'))
    a.add_argument('--out',type=Path)
    a.add_argument('--compare',type=Path,help='Optional primary tables directory')
    opt=a.parse_args()
    out=audit(opt.src)
    if opt.compare:
        x=json.loads((opt.compare/'results.json').read_text(encoding='utf-8'))
        assert x['success']==out['confirmed']
        assert out['physical_search']==json.loads((opt.compare/'audit.json').read_text())['counts']['physical_search']
        for j,t in enumerate(out['tasks']):
            for k,m in enumerate(out['arms']):
                assert abs(x['results'][t]['rates'][m]['mean']-out['successes'][j][k]/3072)<1e-12
        for k,m in enumerate(out['arms'][:3]):
            d=x['results']['macro']['differences'][m]['adjusted']
            np.testing.assert_allclose([d['mean'],d['lo'],d['hi']],
                [out['delta'][k],*out['limits'][k]],atol=1e-12,rtol=0.)
    if opt.out:opt.out.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(out))
