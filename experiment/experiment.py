"""Matched searches on unseen scenes. Run inside followup/ without python -O."""
import hashlib
import json
import sys
import time
from pathlib import Path
from dataclasses import replace
ROOT=Path(__file__).resolve().parent
STUDY=ROOT.parent/'study'
sys.path.insert(0,str(STUDY))
from design import (TASKS,N,Program,fitness,read,save,normalized,initial,public,
                    next_generation,updated,bank_files,CORE)
from calibration import calibrate

BANK=STUDY/'bank'
METHODS=('uniform','guided','paired','calibrated')
DIAGNOSTICS=('reset','fixed')
ZERO=[0,0,0,0]


def splits(t,i):
    assert 0<=i<N
    base=(4+TASKS.index(t))*1000000
    tr=base+1000*i
    return dict(train=[list(range(tr+10*g,tr+10*g+8)) for g in range(8)],
                val=list(range(tr+500,tr+532)),test=list(range(base+100000,base+100128)))


def digest(paths):
    h=hashlib.sha256()
    for path in paths:
        h.update(path.name.encode()+b'\0'+path.read_bytes().replace(b'\r\n',b'\n')+b'\0')
    return h.hexdigest()


def tag(t,i,bank=BANK):
    return digest([STUDY/f for f in CORE]+[ROOT/f for f in
           ['experiment.py','calibration.py','PROTOCOL.md']]+bank_files(t,i,bank))


def start(t,i,bank=BANK):
    p=initial(t,i,bank)
    return {m:(p,[[i*8+k,'qwen'] for k in range(8)],ZERO) for m in METHODS}


def advance(t,i,g,records):
    nxt={}
    for m in METHODS:
        rec=records[m]
        rows=public(rec['rows'])
        pop=[Program(**p) for p in rec['pop']]
        if m=='calibrated':
            kids,links=calibrate(t,i,g,pop,rows)
            mem=ZERO
        else:
            mem=list(updated(rec['memory'],rows,m,g))
            kids,links=next_generation(pop,rows,m,i,g,mem)
        nxt[m]=(kids,links,mem)
    return nxt


def generation(w,t,i,g,parents,cache,stamp):
    """Reuse only an exact (Program, scene) hit within the same matched trial.
    Each use costs one evaluation. No method observes the cache or other arms."""
    ids=splits(t,i)
    calls=0
    def episode(p,seed):
        nonlocal calls
        key=(p,seed)
        if key not in cache:
            cache[key]=normalized(w.episode(p,seed))
            calls+=1
        return cache[key]
    recs={}
    start_time=time.monotonic()
    for m in METHODS:
        pop,links,memory=parents[m]
        rows=[[episode(p,s) for s in ids['train'][g]] for p in pop]
        j=max(range(8),key=lambda j:fitness(rows[j]))
        val=[episode(pop[j],s) for s in ids['val']]
        recs[m]=dict(pop=[p.json() for p in pop],parents=links,memory=memory,
            rows=rows,winner=j,val=val)
    return dict(tag=stamp,generation=g,methods=recs,physical=calls,wall=time.monotonic()-start_time)


def best(records):
    chosen={}
    for m in METHODS:
        g=max(range(8),key=lambda g:fitness(records[g]['methods'][m]['val']))
        rec=records[g]['methods'][m]
        chosen[m]=dict(gen=g,program=rec['pop'][rec['winner']],val=list(fitness(rec['val'])))
    return chosen


def comparators(chosen,records):
    programs={m:Program(**r['program']) for m,r in chosen.items()}
    block=records[1]['methods']['calibrated']
    slot=next((k for k,x in enumerate(block['parents']) if x[1]=='center'),0)
    center=Program(**block['pop'][slot])
    founder=Program(**records[0]['methods']['calibrated']['pop'][0])
    programs['reset']=replace(programs['calibrated'],y=founder.y,z=founder.z,grasp=founder.grasp)
    programs['fixed']=center
    return programs


def replay_generations(load,t,i,bank=BANK):
    """Replay program production and charge ledger from the persisted observations."""
    stamp=tag(t,i,bank)
    ids=splits(t,i)
    cache={}
    pop=start(t,i,bank)
    history=[]
    for g in range(8):
        item=load(f'{t}-{i:02}-g{g}.json.gz')
        assert item['tag']==stamp and item['generation']==g and list(item['methods'])==list(METHODS)
        before=len(cache)
        for m,(ps,links,mem) in pop.items():
            r=item['methods'][m]
            assert r['pop']==[p.json() for p in ps] and links==r['parents'] and mem==r['memory']
            j=max(range(8),key=lambda j:fitness(r['rows'][j]))
            assert r['winner']==j
            for p,rows,scenes in zip([*ps,ps[j]],[*r['rows'],r['val']],
                                      [ids['train'][g]]*8+[ids['val']],strict=True):
                assert [z['seed'] for z in rows]==scenes
                for z in rows:
                    assert cache.setdefault((p,z['seed']),z)==z
        assert item['physical']==len(cache)-before
        history.append(item)
        if g<7:pop=advance(t,i,g,item['methods'])
    return history


def train(w,t,i,out):
    stamp=tag(t,i)
    prefix=f'{t}-{i:02}'
    parents=start(t,i)
    history=[]
    cache={}
    for g in range(8):
        f=out/f'{prefix}-g{g}.json.gz'
        if f.exists():
            rec=read(f)
            assert rec['tag']==stamp and rec['generation']==g
            for m,r in rec['methods'].items():
                assert r['pop']==[p.json() for p in parents[m][0]]
                for p,rows in zip([*parents[m][0],parents[m][0][r['winner']]],
                                  [*r['rows'],r['val']],strict=True):
                    for z in rows:cache[p,z['seed']]=z
        else:
            rec=generation(w,t,i,g,parents,cache,stamp)
            save(f,rec)
        history.append(rec)
        if g<7:parents=advance(t,i,g,rec['methods'])
        print(prefix,g,rec['physical'],round(rec['wall'],2),flush=True)
    return best(history)


def choice_file(out):
    load=lambda name:read(out/name)
    choices={}
    for t in TASKS:
        for i in range(N):
            hist=replay_generations(load,t,i)
            selected=best(hist)
            programs=comparators(selected,hist)
            choices[f'{t}-{i:02}']=dict(tag=tag(t,i),chosen=selected,
                       controls={m:programs[m].json() for m in DIAGNOSTICS})
    f=out/'locked.json'
    if f.exists():assert read(f)==choices
    else:save(f,choices)
    print("locked",len(choices),hashlib.sha256(f.read_bytes()).hexdigest())


def test(w,t,i,out,phase,locks):
    prefix=f'{t}-{i:02}'
    stamp=tag(t,i)
    lock=locks[prefix]
    assert lock['tag']==stamp
    programs={m:Program(**lock['chosen'][m]['program']) for m in METHODS}
    if phase=='test':
        programs.update({m:Program(**lock['controls'][m]) for m in DIAGNOSTICS})
    f=out/f'{prefix}-{phase}.json.gz'
    if f.exists():
        prev=read(f)
        assert prev['tag']==stamp and prev['programs']=={m:p.json() for m,p in programs.items()}
        return
    start_time=time.monotonic()
    ids=splits(t,i)['test']
    rows={m:[] for m in programs}
    if phase=='test':
        for m,p in programs.items():
            rows[m]=[normalized(w.episode(p,s)) for s in ids]
    else:
        for s in reversed(ids):
            for m in reversed(METHODS):rows[m].append(normalized(w.episode(programs[m],s)))
        for v in rows.values():v.reverse()
    save(f,dict(tag=stamp,programs={m:p.json() for m,p in programs.items()},
                rows=rows,wall=time.monotonic()-start_time))
    print(prefix,phase,round(time.monotonic()-start_time,2),flush=True)


def worker(phase,k,n,out):
    assert phase in ('train','test','repeat')
    locks=None if phase=='train' else read(out/'locked.json')
    from world import World
    for j in range(len(TASKS)):
        t=TASKS[(j+k)%len(TASKS)]
        w=World(t)
        try:
            for i in range(k,N,n):
                if phase=='train':train(w,t,i,out)
                else:test(w,t,i,out,phase,locks)
        finally:w.close()


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Python assertions required')
    if sys.argv[1]=='lock':choice_file(Path(sys.argv[2]))
    else:worker(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),Path(sys.argv[4]))
