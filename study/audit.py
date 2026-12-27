"""Reconstruct the search from the compressed rows and verify provenance without a GPU."""
from collections import Counter
import csv, json, argparse, math
from pathlib import Path
import numpy as np
from design import (TASKS,METHODS,LABELS,N,Program,BUDGET,fitness,read,save,normalized,
    initial,splits,updated,public,next_generation,quartet,compare_rows,fingerprint,bank_files)
from generate import SHA,WORDS,prompt_for

CAPACITY=('train','val','test','repeat','probe','noise')


def verify_bank(task,i,bank):
    usage=Counter()
    for j,path in enumerate(bank_files(task,i,bank)):
        rec=read(path)
        assert rec['seed']==10000000+(i*8+j)*10+TASKS.index(task)
        assert rec['prompt']==prompt_for(task) and rec['model_sha256']==SHA
        *names,tag,y,z=rec['text'].split()
        assert rec['scaffold']==(j==0) and tag=='bias' and 4<=len(names)<=8
        assert ''.join(WORDS[w] for w in names)==rec['ops']
        assert (int(y),int(z))==(rec['y'],rec['z']) and max(abs(int(y)),abs(int(z)))<=9
        counts=rec['usage']
        assert counts['total_tokens']==counts['prompt_tokens']+counts['completion_tokens']
        usage.update(counts)
        usage.update(calls=1,scaffolds=int(j==0),seconds=rec['seconds'])
    return usage


def verify_split(task,small=False):
    first=splits(task,0,small)
    assert first['noise']==first['test'][:len(first['noise'])]
    seen=set()
    for i in range(1 if small else N):
        s=splits(task,i,small)
        assert all(s[k]==first[k] for k in ('probe','test','noise'))
        for batch in s['train']+[s['val']]:
            assert len(set(batch))==len(batch) and seen.isdisjoint(batch)
            seen.update(batch)
    for k in ('test','probe'):
        assert len(set(first[k]))==len(first[k]) and seen.isdisjoint(first[k])
        seen.update(first[k])
    return seen


def check_rows(rows,ids,task,program):
    assert [r['seed'] for r in rows]==ids
    for r in rows:
        assert 0<r['steps']<=BUDGET[task]
        assert len(r['ends'])==len(r['notes']) and r['ends']==sorted(r['ends'],reverse=True)
        assert all(BUDGET[task]-r['steps']<=v<=BUDGET[task] for v in r['ends'])
        assert program.ops.startswith(''.join(n[0] for n in r['notes']))
        assert type(r['success']) is bool and type(r['native']) is bool
        assert math.isfinite(r['progress']) and 0<=r['progress']<=1.00001
        if task=='peg':
            assert r['success']==r['native']
        elif r['success']:
            assert r['native'] and r['held'] and r['tool_contact'] and not r['direct']


def flags(r,p,task):
    # Reaching the final tick does not by itself establish that an action was cut short.
    # "unstarted" counts only opcodes known not to have run. The last may also be partial.
    return dict(strict=int(r['success']),native=int(r['native']),held=int(r['held']),
        touched=int(r['tool_contact']),direct=int(r['direct']),ticks=r['steps'],
        at_limit=int(r['steps']==BUDGET[task]),
        unstarted=int(bool(r['ends']) and r['ends'][-1]==0 and len(r['notes'])<len(p.ops)),
        vision_error=int(bool(r['vision'])),ik_flag=int(bool(r['ik'])),
        missing_stroke=int('F' not in [n[0] for n in r['notes']]))


def select_failure(r,task):
    if r['success']:return 'success'
    if r['vision']:return 'perception'
    if task!='peg':
        if r['direct']:return 'direct_contact'
        if not r['held']:return 'no_two_fingers'
        if not r['tool_contact']:return 'no_held_contact'
    if not any(n[0]=='F' for n in r['notes']):return 'no_stroke'
    if r['native']:return 'strict_only'
    return 'terminal_miss'


def audit(root='runs',bank='bank',small=False,trials=None,tasks=TASKS):
    if not __debug__:raise RuntimeError('Assertions required')
    root=Path(root)
    n=trials or (1 if small else N)
    assert 1<=n<=(1 if small else N)
    counts,clocks,bill=Counter(),Counter(),Counter()
    final,curve,comparisons,mismatches,probes= [],[],[],[],[]
    bundles={}
    seen=set()
    for task in tasks:
        split=verify_split(task,small)
        assert seen.isdisjoint(split)
        seen.update(split)
        taskrows={key:[] for key in ('test','native','noise','probe','probe_ticks','probe_limit',
                                     'probe_unstarted','replay','curve')}
        for i in range(n):
            ids=splits(task,i,small)
            digest=fingerprint(task,i,bank)
            bill.update(verify_bank(task,i,bank))
            refs=[]
            selections=[]
            curves=[]
            block=None
            for method in METHODS:
                folder=root/f'{task}-{i:02}-{method}'
                pop=initial(task,i,bank)
                memory=(0,)*4
                parents=[[i*8+j,'qwen'] for j in range(8)]
                best=None
                charged=0
                path=[]
                seconds=0.
                for g,scenes in enumerate(ids['train']):
                    rec=read(folder/f'g{g}.json.gz')
                    assert rec['hash']==digest and rec['parents']==parents
                    assert rec['pop']==[p.json() for p in pop]
                    assert rec['memory']==list(memory) and len(pop)==8
                    for p,row in zip(pop,rec['rows'],strict=True):
                        check_rows(row,scenes,task,p)
                    top=max(range(8),key=lambda j:fitness(rec['rows'][j]))
                    assert rec['winner']==top
                    check_rows(rec['val'],ids['val'],task,pop[top])
                    score=fitness(rec['val'])
                    if best is None or score>best[0]:best=(score,g,pop[top])
                    counts['train']+=len(scenes)*8
                    counts['val']+=len(ids['val'])
                    clocks['search']+=rec['wall']
                    seconds+=rec['wall']
                    charged+=len(scenes)*8+len(ids['val'])
                    path.append(best[0][0]/len(ids['val']))
                    curve.append(dict(task=task,trial=i,method=method,generation=g+1,
                        episodes=charged,train=fitness(rec['rows'][top])[0]/len(scenes),
                        validation=score[0]/len(ids['val']),best=path[-1],
                        incumbent_generation=best[1]+1))
                    if g==len(ids['train'])-1:
                        if method=='adaptive':
                            block=quartet(pop[0])
                            assert block==pop[:4]
                        break
                    obs=public(rec['rows'])
                    memory=updated(memory,obs,method,g)
                    pop,parents=next_generation(pop,obs,method,i,g,memory)
                curves.append(path)
                ref=read(folder/'test.json.gz')
                p=best[2]
                assert ref['hash']==digest and ref['gen']==best[1] and ref['program']==p.json()
                check_rows(ref['rows'],ids['test'],task,p)
                refs.append(ref['rows'])
                selections.append(p)
                counts['test']+=len(ref['rows'])
                clocks['test']+=ref['wall']
                totals=Counter()
                for r in ref['rows']:totals.update(flags(r,p,task))
                final.append(dict(task=task,trial=i,method=method,gen=best[1]+1,**p.json(),
                        validation_best=path[-1],n=len(ref['rows']),**totals,
                        search_wall=seconds,test_wall=ref['wall']))
            taskrows['curve'].append(curves)
            taskrows['test'].append([[r['success'] for r in line] for line in refs])
            taskrows['native'].append([[r['native'] for r in line] for line in refs])
            for mode in ('repeat','probe','noise'):
                rec=read(root/f'{task}-{i:02}-checks'/(mode+'.json.gz'))
                assert rec['hash']==digest
                pop=block if mode=='probe' else selections
                assert rec['programs']==[p.json() for p in pop]
                scenes=ids['test'] if mode=='repeat' else ids[mode]
                clocks[mode]+=rec['wall']
                for j,(p,line) in enumerate(zip(pop,rec['rows'],strict=True)):
                    check_rows(line,scenes,task,p)
                    counts[mode]+=len(line)
                    if mode=='repeat':
                        delta=compare_rows(refs[j],line)
                        assert delta==rec['mismatch'][METHODS[j]]
                        for x,y in zip(refs[j],line,strict=True):
                            if x!=y:
                                keys=[k for k in x if x[k]!=y[k]]
                                mismatches.append(dict(task=task,trial=i,method=METHODS[j],seed=x['seed'],
                                            fields=','.join(keys),changed=x['success']!=y['success']))
                    if mode=='probe':
                        c=Counter()
                        for r in line:c.update(flags(r,p,task))
                        probes.append(dict(task=task,trial=i,route=LABELS[j],n=len(line),**p.json(),**c))
                    if mode=='noise':
                        for ix,r in enumerate(refs[j]):
                            comparisons.append(dict(task=task,trial=i,method=METHODS[j],seed=r['seed'],
                                **flags(r,p,task),failure=select_failure(r,task),
                                noisy=int(line[ix]['success']) if ix<len(line) else ''))
                taskrows['replay' if mode=='repeat' else mode].append(
                    [[r['success'] for r in line] for line in rec['rows']])
                if mode=='probe':
                    for key,metric in [('probe_ticks','ticks'),('probe_limit','at_limit'),('probe_unstarted','unstarted')]:
                        taskrows[key].append([[flags(r,p,task)[metric] for r in line] for p,line in zip(pop,rec['rows'])])
        bundles[task]={k:np.asarray(v,dtype=np.float64) for k,v in taskrows.items()}
    mult=n*len(tasks)*4
    expected=[32,6,4,4,2,2] if small else [512,256,128,128,64,64]
    assert [counts[k] for k in CAPACITY]==[mult*j for j in expected]
    return dict(tasks=list(tasks),trials=n,small=small,counts=dict(counts),total=sum(counts.values()),
        worker_seconds=dict(clocks),bank=dict(bill),mismatches=len(mismatches),
        changed=sum(v['changed'] for v in mismatches)),bundles,dict(
        programs=final,curves=curve,episodes=comparisons,interventions=probes,differences=mismatches)


def write_tables(folder,tables):
    folder=Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    for tag,rows in tables.items():
        fields=list(rows[0]) if rows else ['task','trial','method','seed','fields','changed']
        with (folder/(tag+'.csv')).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n')
            w.writeheader()
            w.writerows(rows)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--root',default='runs')
    a.add_argument('--bank',default='bank')
    a.add_argument('--small',action='store_true')
    a.add_argument('--tasks',nargs='+',choices=TASKS,default=TASKS)
    a.add_argument('--out',type=Path,default=Path('tables'))
    opt=a.parse_args()
    audit_result,arrays,tables=audit(opt.root,opt.bank,opt.small,tasks=opt.tasks)
    print(json.dumps(audit_result,indent=2))
    write_tables(opt.out,tables)
    save(opt.out/'audit.json',audit_result)
