"""Audit the entire experimental record and rebuild the tables without a GPU."""
import csv
import gzip
import json
import io
import argparse
from pathlib import Path
from collections import Counter
import zipfile
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
import numpy as np
from experiment import (BANK,DIAGNOSTICS,METHODS,N,TASKS,Program,read,tag,fitness,
                        best,comparators,replay_generations,splits)
from analyze import crossed,interval,SEED,BOOT
from audit import check_rows,verify_bank,flags,select_failure
from develop import grid

ALL=METHODS+DIAGNOSTICS
TASK_LABELS=dict(peg="Insertion",tool="Hook",poke="Poke")
LABELS=dict(uniform="Uniform",guided="Guided",paired="Paired",calibrated="Calibrated",
            reset="Reset",fixed="Fixed")


def write(path,obj):
    data=json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    path.write_text(data,encoding='utf-8',newline='\n')


def table(path,rows):
    s=io.StringIO(newline='')
    w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    path.write_bytes(s.getvalue().encode('utf-8'))


class Evidence:
    def __init__(self,path):
        self.path=path
        self.z=None if path.is_dir() else zipfile.ZipFile(path)
        if self.z:
            names=self.z.namelist()
            assert len(names)==len(set(names))
        self.seen=set()
    def load(self,name):
        return self.get("runs/"+name)
    def get(self,name):
        self.seen.add(name)
        if self.z:
            data=self.z.read(name)
            return json.loads(gzip.decompress(data) if name.endswith('.gz') else data)
        return read(self.path/name)
    def check(self):
        if self.z:
            assert self.seen==set(self.z.namelist())
            self.z.close()


def pilots(ev,seen):
    summary=[]
    for phase,b,n in [('grid',7000000,32),('timing',7200000,32),('check',7400000,128)]:
        for j,t in enumerate(('peg','tool')):
            seeds=list(range(b+100000*j,b+100000*j+n))
            assert seen.isdisjoint(seeds)
            seen.update(seeds)
            for k,p in enumerate(grid(t,phase)):
                r=ev.get(f'dev/{phase}-{t}-{k:03}.json.gz')
                assert r['task']==t and r['p']==p.json()
                check_rows(r['rows'],seeds,t,p)
                summary.append(dict(phase=phase,task=t,k=k,**p.json(),n=n,
                             successes=fitness(r['rows'])[0],seconds=r['wall']))
    assert sum(r['n'] for r in summary)==16896
    return summary


def collect(ev,bank):
    if not __debug__:raise RuntimeError('Assertions required')
    programs=[];curves=[];ledger=[];seen=set()
    tokens=Counter()
    counts=Counter()
    elapsed=Counter()
    data={t:np.zeros((N,len(ALL),128),dtype=float) for t in TASKS}
    lock=ev.load('locked.json')
    assert set(lock)=={f'{t}-{i:02}' for t in TASKS for i in range(N)}
    dev=pilots(ev,seen)
    for t in TASKS:
        testids=splits(t,0)['test']
        assert len(set(testids))==128 and seen.isdisjoint(testids)
        seen.update(testids)
        for i in range(N):
            name=f'{t}-{i:02}'
            ids=splits(t,i)
            assert testids==ids['test'] and len(ids['val'])==32 and len(ids['train'])==8
            for batch in [*ids['train'],ids['val']]:
                assert len(set(batch))==len(batch) and seen.isdisjoint(batch)
                seen.update(batch)
            tokens.update(verify_bank(t,i,bank))
            hist=replay_generations(ev.load,t,i,bank)
            chosen=best(hist)
            programs_here=comparators(chosen,hist)
            stamp=tag(t,i,bank)
            assert lock[name]==dict(tag=stamp,chosen=chosen,
                controls={m:programs_here[m].json() for m in DIAGNOSTICS})
            running=Counter()
            for g,r in enumerate(hist):
                assert len(ids['train'][g])==8
                for m,rec in r['methods'].items():
                    assert len(rec['pop'])==len(rec['rows'])==8
                    for p,rows in zip(rec['pop'],rec['rows'],strict=True):
                        check_rows(rows,ids['train'][g],t,Program(**p))
                    check_rows(rec['val'],ids['val'],t,Program(**rec['pop'][rec['winner']]))
                    counts['charged']+=96
                    rate=fitness(rec['val'])[0]/32
                    running[m]=max(running[m],rate)
                    curves.append(dict(task=t,trial=i,method=m,generation=g+1,
                                      charged=(g+1)*96,validation=rate,best=running[m]))
                counts['physical_search']+=r['physical']
                elapsed['search']+=r['wall']
                ledger.append(dict(task=t,trial=i,generation=g+1,charged=384,
                                   simulated=r['physical'],seconds=r['wall']))
            test=ev.load(name+'-test.json.gz')
            replay=ev.load(name+'-repeat.json.gz')
            assert test['tag']==replay['tag']==stamp
            assert test['programs']=={m:programs_here[m].json() for m in ALL}
            assert replay['programs']=={m:programs_here[m].json() for m in METHODS}
            assert set(test['rows'])==set(ALL) and set(replay['rows'])==set(METHODS)
            elapsed['test_and_diagnostics']+=test['wall']
            elapsed['repeat']+=replay['wall']
            for j,m in enumerate(ALL):
                rows=test['rows'][m]
                p=programs_here[m]
                check_rows(rows,testids,t,p)
                counts['test' if m in METHODS else 'diagnostics']+=len(rows)
                if m in METHODS:
                    repeat=replay['rows'][m]
                    check_rows(repeat,testids,t,p)
                    counts['repeat']+=len(repeat)
                    if repeat!=rows:
                        raise ValueError(f'Test replay mismatch in {name}, {m}')
                a=data[t][i,j]
                a[:]=[int(r['success']) for r in rows]
                totals=Counter()
                for r in rows:
                    totals.update(flags(r,p,t))
                    totals.update(['reason_'+select_failure(r,t)])
                programs.append(dict(task=t,trial=i,method=m,
                    generation=chosen[m]['gen']+1 if m in METHODS else '',
                    validation=running[m] if m in METHODS else '',**p.json(),n=len(rows),
                    **{k:totals[k] for k in ('strict','native','held','touched','direct','ticks',
                       'at_limit','unstarted','vision_error','ik_flag','missing_stroke')},
                    **{'reason_'+k:totals['reason_'+k] for k in ('success','perception','direct_contact',
                      'no_two_fingers','no_held_contact','no_stroke','strict_only','terminal_miss')}))
    assert counts['charged']==221184 and counts['test']==counts['repeat']==36864
    assert counts['diagnostics']==18432 and tokens['calls']==576
    assert 0<counts['physical_search']<=counts['charged']
    counts['search_hits']=counts['charged']-counts['physical_search']
    counts['physical_study']=counts['physical_search']+counts['test']+counts['repeat']+counts['diagnostics']
    counts['dev']=sum(row['n'] for row in dev)
    counts['replay_mismatches']=0
    elapsed['dev']=sum(row['seconds'] for row in dev)
    ev.check()
    return data,dict(counts=counts,worker_seconds=elapsed,shared_bank=tokens),dict(
        programs=programs,curves=curves,ledger=ledger,pilots=dev)

def contrast(a,samples,macro):
    rates={m:interval(a[:,k,:].mean(),samples[:,k]) for k,m in enumerate(ALL)}
    delta={}
    primary=ALL.index('calibrated')
    for k,m in enumerate(ALL):
        if k==primary:continue
        d=(a[:,primary]-a[:,k]).mean(axis=1)
        b=samples[:,primary]-samples[:,k]
        x=interval(d.mean(),b)
        if macro and m in METHODS:
            x['adjusted']=interval(d.mean(),b,.05/3)
        leave=(d.sum()-d)/(len(d)-1)
        x.update(leave_min=float(leave.min()),leave_max=float(leave.max()),
                 wins=int((d>1e-10).sum()),ties=int((abs(d)<=1e-10).sum()),
                 losses=int((d< -1e-10).sum()))
        delta[m]=x
    return dict(rates=rates,differences=delta)


def inference(data):
    rng=np.random.default_rng(SEED)
    mats=[data[t] for t in TASKS]
    sims=[crossed(x,rng,BOOT) for x in mats]
    results={t:contrast(a,b,False) for t,a,b in zip(TASKS,mats,sims)}
    results['macro']=contrast(np.mean(mats,axis=0),np.mean(sims,axis=0),True)
    dif=results['macro']['differences']
    passed=dif['uniform']['mean']>=.05 and all(dif[m]['adjusted']['lo']>0 for m in METHODS[:-1])
    return dict(seed=SEED,draws=BOOT,success=bool(passed),results=results)


def report(src=Path('evidence.zip'),out=Path('tables'),bank=BANK):
    data,audit,tables=collect(Evidence(src),bank)
    findings=inference(data)
    out.mkdir(exist_ok=True,parents=True)
    for k,v in tables.items():table(out/(k+'.csv'),v)
    write(out/'audit.json',audit)
    write(out/'results.json',findings)
    print(audit)
    for t,r in findings['results'].items():
        print(t,' '.join(f"{m}={x['mean']:.5f}" for m,x in r['rates'].items()))
    for m,x in findings['results']['macro']['differences'].items():
        print('Calibrated minus',m,*(round(100*x.get('adjusted',x)[k],3) for k in ('mean','lo','hi')),
              'adjusted' if 'adjusted' in x else 'descriptive')
    gain = findings['results']['macro']['differences']['uniform']['adjusted']['mean']
    print(f"Contact calibration (Calibrated minus Uniform): {100*gain:+.2f} percentage points")


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--src',type=Path,default=Path('evidence.zip'))
    a.add_argument('--out',type=Path,default=Path('tables'))
    a.add_argument('--bank',type=Path,default=BANK)
    report(**vars(a.parse_args()))
