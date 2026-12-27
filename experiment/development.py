"""Descriptive paired development comparisons. Only the original 32-scene grid."""
from collections import defaultdict
from dataclasses import replace
from score import Evidence,Program,write,Path,grid,table
import argparse
import numpy as np


def describe(ev):
    results={}
    outcomes=[]
    for j,t in enumerate(('peg','tool')):
        programs=grid(t,'grid')
        data={p:ev.get(f'dev/grid-{t}-{k:03}.json.gz') for k,p in enumerate(programs)}
        pairs=[]
        for p,a in data.items():
            if t=='peg':
                if p.ops!='ASCPF':continue
                q=replace(p,ops='ASCPWF')
            else:
                if p.grasp:continue
                q=replace(p,grasp=8)
            b=data[q]
            assert a['p']==p.json() and b['p']==q.json()
            arr=[]
            for x,y in zip(a['rows'],b['rows'],strict=True):
                assert x['seed']==y['seed']
                arr.append([int(x['success']),int(y['success'])])
            pairs.append(arr)
        mat=np.array(pairs)
        assert mat.shape==((24 if t=='peg' else 36),32,2)
        d=mat[:,:,1]-mat[:,:,0]
        per_scene=mat.mean(axis=0)
        scene_d=d.mean(axis=0)
        for k,r in enumerate(per_scene):
            outcomes.append(dict(task=t,scene=7000000+100000*j+k,baseline=r[0],
                                 edited=r[1],difference=scene_d[k]))
        results[t]=dict(configurations=len(pairs),scenes=32,pairs=int(d.size),
           baseline=int(mat[:,:,0].sum()),edited=int(mat[:,:,1].sum()),
           gained=int((d==1).sum()),lost=int((d==-1).sum()),tied=int((d==0).sum()),
           before=float(per_scene[:,0].mean()),after=float(per_scene[:,1].mean()),delta=float(d.mean()),
           scenes_helped=int((scene_d>0).sum()),scenes_hurt=int((scene_d<0).sum()))
    return results,outcomes


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--src',type=Path,default=Path('evidence.zip'))
    a.add_argument('--out',type=Path,default=Path('tables'))
    opt=a.parse_args()
    opt.out.mkdir(exist_ok=True,parents=True)
    stats,rows=describe(Evidence(opt.src))
    write(opt.out/'development.json',stats)
    table(opt.out/'development.csv',rows)
    print(stats)
