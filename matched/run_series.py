"""Run train, then seal, then test in separate invocations. Resume at a generation."""
from methods import *
import argparse, time, subprocess, os, json, math, datetime

def training(w,t,i,folder,token):
    train,val=seeds(t,i)
    cache={}
    line={m:start(t,i) for m in NAMES}
    begin=time.monotonic()
    def call(p,s):
        if (p,s) not in cache:cache[p,s]=normalized(w.episode(p,s))
        return cache[p,s]
    for g,scenes in enumerate(train):
        path=folder/f'{t}-{i:02}-{g}.json.gz'
        tm=time.monotonic()
        old=len(cache)
        if path.exists():
            rec=read(path)
            assert rec['stamp']==token
            for m,b in rec['arms'].items():
                ps,tags=line[m]
                assert [p.json() for p in ps]==b['pop'] and tags==b['parents']
                for p,rows in zip(ps+[ps[b['winner']]],b['rows']+[b['val']],strict=True):
                    for r in rows:assert cache.setdefault((p,r['seed']),r)==r
            if g==1:
                for r in rec['fixedval']:assert cache.setdefault((Program(**rec['fixed']),r['seed']),r)==r
            assert len(cache)-old==rec['calls']
        else:
            rec=dict(stamp=token,t=t,i=i,g=g,arms={})
            for m,(ps,tags) in line.items():
                rows=[[call(p,s) for s in scenes] for p in ps]
                j=max(range(8),key=lambda j:fitness(rows[j]))
                b=dict(pop=[p.json() for p in ps],parents=tags,rows=rows,winner=j,val=[call(ps[j],s) for s in val])
                rec['arms'][m]=b
            if g==1:
                fixed=line['calibrated'][0][1]
                assert fixed==center(t,Program('ASCPF'),True)
                assert all(line[m][0][1]==fixed for m in ('warm','random','pairs','angles'))
                rec['fixed']=fixed.json()
                rec['fixedval']=[call(fixed,s) for s in val]
            rec.update(calls=len(cache)-old,seconds=round(time.monotonic()-tm,4))
            save(path,rec)
        if g<7:line={m:advance(m,t,i,g,line[m][0],rec['arms'][m]['rows']) for m in NAMES}
        print('train',t,i,g,rec['calls'],rec['seconds'],flush=True)
    print('trained',t,i,len(cache),round(time.monotonic()-begin,3),flush=True)

def select(folder,token):
    winners={}
    for t in TASKS:
        for i in range(N):
            key=f'{t}-{i:02}'
            data=[read(folder/f'{key}-{g}.json.gz') for g in range(8)]
            assert all(r['stamp']==token and (r['t'],r['i'],r['g'])==(t,i,g) for g,r in enumerate(data))
            winners[key]={m:best([r['arms'][m] for r in data]) for m in NAMES}
            assert data[1]['fixed']==center(t,Program('ASCPF'),True).json()
    return dict(stamp=token,chosen=winners,fixed={t:center(t,Program('ASCPF'),True).json() for t in TASKS})

def seal(folder,token):
    path=folder/'selection.json'
    obj=select(folder,token)
    if path.exists():assert read(path)==obj
    else:save(path,obj)
    print('SEALED',hashlib.sha256(path.read_bytes()).hexdigest())

def testing(w,t,chunk,folder,token,reverse=False):
    pth=folder/'selection.json'
    plan=read(pth)
    assert plan['stamp']==token
    sha=hashlib.sha256(pth.read_bytes()).hexdigest()
    assert sha==os.environ['MIPT_LOCK']
    programs={'fixed':Program(**plan['fixed'][t])}
    for i in range(N):
        for m,b in plan['chosen'][f'{t}-{i:02}'].items():
            programs[f'{i:02}-{m}']=Program(**b['p'])
    if reverse:programs=dict(reversed(list(programs.items())))
    for s in test_seeds(t)[chunk::16]:
        if reverse and s-test_seeds(t)[0] not in (0,31,62,93,124):continue
        stage='reverse' if reverse else 'test'
        path=folder/f'{stage}-{t}-{s}.json.gz'
        if path.exists():
            assert read(path)['lock']==sha
            continue
        starttime=time.monotonic()
        # Independent test scenes are shared across all locked programs.
        unique=list(dict.fromkeys(programs.values()))
        episodes=[normalized(w.episode(p,s)) for p in unique]
        rec=dict(stamp=token,lock=sha,t=t,seed=s,bank=[p.json() for p in unique],
            rows=episodes,assign={key:unique.index(p) for key,p in programs.items()},
            seconds=round(time.monotonic()-starttime,4))
        save(path,rec)
        print(stage,t,s,len(unique),rec['seconds'],flush=True)

def worker(stage,rank,n,folder):
    from world import World
    import logging
    logging.getLogger("mani_skill").setLevel(logging.ERROR)
    token=stamp()
    for t in TASKS:
        w=World(t)
        try:
            items=range(rank,N if stage=='train' else 16,n)
            for i in items:
                if stage=='train':training(w,t,i,folder,token)
                else:testing(w,t,i,folder,token,stage=='reverse')
        finally:w.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['train','test','reverse','seal','stamp'])
    parser.add_argument('rank',type=int,nargs='?',default=0)
    parser.add_argument('count',type=int,nargs='?',default=1)
    parser.add_argument('folder',nargs='?',default='runs',type=Path)
    a=parser.parse_args()
    assert __debug__ and 0<=a.rank<a.count
    if a.stage=='seal':seal(a.folder,stamp())
    elif a.stage=='stamp':print(stamp())
    else:worker(a.stage,a.rank,a.count,a.folder)

