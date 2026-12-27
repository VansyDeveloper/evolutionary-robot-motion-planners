"""Pair every policy with its clean, time-matched zero-command control."""
from pathlib import Path
import json,gzip,zipfile,hashlib
from collections import Counter
import numpy as np
from timing import bank
from series import Skill,asdict,sha
D=Path(__file__).resolve().parent
def read(z,f):return json.loads(gzip.decompress(z.read(f)))
def compute(source,choices):
    sig=(D/'timing.txt').read_text()
    assert sha((D/'timing.py').read_bytes().replace(b'\r\n',b'\n')) in sig
    assert sha((D/'timing.zip').read_bytes()) in sig
    store=bank(choices)
    assert len(store)==10
    tab=[['block','scene','on','zero','off','steps','error_mm','angle_rad','measured_mm']]
    with zipfile.ZipFile(D/'timing.zip') as z:
        assert z.testzip() is None and len(z.namelist())==96
        yes,zero,off=np.zeros((3,17,96),dtype='i8')
        for j in range(96):
            a=read(source,f'test-{j:02}.json.gz')
            trials=read(z,f'zero-{j:02}.json.gz')
            assert len(trials)==10
            for i in range(17):
                key=f'{i:02}/library/3' if i<16 else 'single/on'
                minus=f'{i:02}/off/3' if i<16 else 'single/off'
                on=a['rows'][a['assign'][key]]
                ctrl=a['rows'][a['assign'][minus]]
                alt=trials[store.index(Skill(**choices[key]))]
                assert alt['seed']==43000000+j and on['steps']==alt['steps']
                assert (alt['distance']<=5 and alt['angle']<=.2)==alt['success']
                assert not alt['vision'] and not alt['ik']
                assert abs(np.linalg.norm(alt['relative'][:3])-alt['distance'])<.003
                l=next(x for x in on['notes'] if x[0]=='servo')
                same=next(x for x in alt['notes'] if x[0]=='servo')
                assert on['notes'][:on['notes'].index(l)]==alt['notes'][:alt['notes'].index(same)]
                if l[1] is None:assert on==alt
                else:assert same==['servo',0.,l[2]] and alt['steps']==ctrl['steps']+9
                yes[i,j]=on['success'];zero[i,j]=alt['success'];off[i,j]=ctrl['success']
                tab.append([i if i<16 else -1,alt['seed'],yes[i,j],zero[i,j],off[i,j],alt['steps'],
                            alt['distance'],alt['angle'],l[1]])
    rng=np.random.default_rng(271242)
    p=rng.multinomial(16,[1/16]*16,20000)
    q=rng.multinomial(96,[1/96]*96,20000)
    def describe(x,y):
        d=x-y
        rates=100*((p@d)*q).sum(axis=1)/d.size if d.ndim==2 else 100*(q@d)/96
        return dict(n=int(d.size),success_a=int(x.sum()),success_b=int(y.sum()),better=int((d>0).sum()),worse=int((d<0).sum()),
                    pp=100*float(d.mean()),interval=np.percentile(rates,[2.5,97.5]).tolist())
    return dict(on_zero=describe(yes[:-1],zero[:-1]),zero_off=describe(zero[:-1],off[:-1]),
                fixed_on_zero=describe(yes[-1],zero[-1]),fixed_zero_off=describe(zero[-1],off[-1])),tab
