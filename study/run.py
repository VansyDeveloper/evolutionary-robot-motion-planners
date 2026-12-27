"""One complete search or one matched replication. All checkpoints are atomic."""
import argparse
import time
from pathlib import Path
from design import (TASKS,METHODS,ROUTES,Program,fitness,read,save,normalized,initial,
                    splits,updated,public,next_generation,quartet,compare_rows,fingerprint)


def batch(w,p,ids):
    return [normalized(w.episode(p,seed)) for seed in ids]


def search(w,folder,task,i,m,small,bank):
    ids=splits(task,i,small)
    tag=fingerprint(task,i,bank)
    base=folder/f'{task}-{i:02}-{m}'
    pop=initial(task,i,bank)
    parents=[[i*8+j,'qwen'] for j in range(8)]
    memory=(0,)*4
    best=None
    for g,scenes in enumerate(ids['train']):
        f=base/f'g{g}.json.gz'
        if f.exists():
            rec=read(f)
        else:
            t=time.monotonic()
            rows=[[] for p in pop]
            for seed in scenes:
                for j,p in enumerate(pop):
                    rows[j].append(normalized(w.episode(p,seed)))
            win=max(range(8),key=lambda j:fitness(rows[j]))
            val=batch(w,pop[win],ids['val'])
            rec=dict(hash=tag,pop=[p.json() for p in pop],parents=parents,memory=list(memory),
                     rows=rows,winner=win,val=val,wall=time.monotonic()-t)
            save(f,rec)
        assert rec['hash']==tag and rec['pop']==[p.json() for p in pop] and rec['parents']==parents
        assert rec['memory']==list(memory)
        assert [r['seed'] for r in rec['val']]==ids['val']
        score=fitness(rec['val'])
        if best is None or score>best[0]:
            best=(score,g,pop[rec['winner']])
        if g+1<len(ids['train']):
            rows=public(rec['rows'])
            memory=updated(memory,rows,m,g)
            pop,parents=next_generation(pop,rows,m,i,g,memory)
        print(task,i,m,g,score,round(rec['wall'],2),flush=True)
    test=base/'test.json.gz'
    if not test.exists():
        t=time.monotonic()
        result=batch(w,best[2],ids['test'])
        save(test,dict(hash=tag,gen=best[1],program=best[2].json(),rows=result,wall=time.monotonic()-t))
    saved=read(test)
    assert saved['hash']==tag and saved['gen']==best[1] and saved['program']==best[2].json()


def check(w,folder,task,i,small,bank):
    """Interleave the four methods. Measure noise and independent intervention arms."""
    ids=splits(task,i,small)
    tag=fingerprint(task,i,bank)
    candidates={}
    for m in METHODS:
        ref=read(folder/f'{task}-{i:02}-{m}'/'test.json.gz')
        assert ref['hash']==tag
        candidates[m]=ref
    last=read(folder/f'{task}-{i:02}-adaptive'/f'g{len(ids["train"])-1}.json.gz')
    # One common genotype from the final intervention block, never chosen on test data.
    group=quartet(Program(**last['pop'][0]))
    assert [p.json() for p in group]==last['pop'][:4]
    verification=folder/f'{task}-{i:02}-checks'
    for mode in ('repeat','probe','noise'):
        f=verification/(mode+'.json.gz')
        if f.exists():
            assert read(f)['hash']==tag
            continue
        t=time.monotonic()
        w.noise=mode=='noise'
        scenes=ids['test'] if mode=='repeat' else ids[mode]
        programs=(group if mode=='probe' else [Program(**candidates[m]['program']) for m in METHODS])
        rows=[[] for p in programs]
        for seed in reversed(scenes):
            for j in (3,1,2,0):
                rows[j].append(normalized(w.episode(programs[j],seed)))
        for entries in rows:entries.reverse()
        delta={}
        if mode=='repeat':
            for j,m in enumerate(METHODS):
                delta[m]=compare_rows(candidates[m]['rows'],rows[j])
        save(f,dict(hash=tag,programs=[p.json() for p in programs],rows=rows,
                    mismatch=delta,wall=time.monotonic()-t))
        print(mode,task,i,[len(v) for v in delta.values()],flush=True)
    w.noise=False


def execute(task,i,method,root='runs',small=False,bank='bank'):
    from world import World
    if not __debug__: raise RuntimeError('Assertions required')
    w=World(task)
    try:
        if method=='checks':
            check(w,Path(root),task,i,small,bank)
        else:
            search(w,Path(root),task,i,method,small,bank)
    finally:
        w.close()


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('task',choices=TASKS)
    a.add_argument('i',type=int)
    a.add_argument('method',choices=(*METHODS,'checks'))
    a.add_argument('--root',default='runs')
    a.add_argument('--bank',default='bank')
    a.add_argument('--small',action='store_true')
    execute(**vars(a.parse_args()))

