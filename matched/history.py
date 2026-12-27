"""Recount historical contributions, candidate diversity and terminal diagnostics."""
import gzip, json, zipfile, collections, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(p):return json.loads((ROOT/p).read_bytes())
def signature(p):return tuple(p[k] for k in 'ops y z grasp lift slow retry servo'.split())
def scan():
    chosen=load('experiment/locked.json')
    hist=load('lab/history.json')
    output={}
    total=[0,0,0]
    with zipfile.ZipFile(ROOT/'experiment/evidence.zip') as archive:
        def data(t,i,g):return json.loads(gzip.decompress(archive.read(f'runs/{t}-{i:02}-{g}.json.gz')))
        for task in ('peg','tool','poke'):
            stat=collections.Counter()
            ops=collections.Counter()
            unique=set();selected=set();centres=set()
            labels=('uniform','guided','paired','calibrated','fixed','reset')
            counts={m:collections.Counter() for m in labels}
            for i in range(24):
                key=f'{task}-{i:02}'
                pick=chosen[key]['chosen']
                past=hist[task][i]['history']
                founders=set(signature(p) for p in past[0]['pop'])
                j=signature(pick['calibrated']['program'])
                ops[j[0]]+=1
                selected.add(j)
                for g,h in enumerate(past[1:],start=1):
                    for p in h['pop']:
                        if p['origin'][1]!='elite':unique.add(signature(p))
                        if g==1 and p['origin'][1]=='center':
                            centres.add(signature(p))
                            stat['selected_is_fixed']+=j==signature(p)
                    stat[f'g{g}_includes_founder']+=bool(founders.intersection(signature(p) for p in h['pop']))
                    stat[f'g{g}_won_by_founder']+=signature(h['pop'][h['winner']]) in founders
                stat['final_initial_matches']+=j in founders
                assert all(x==0 for x in (stat['g1_won_by_founder'],stat['g2_includes_founder'],stat['final_initial_matches']))
                rows=data(task,i,'test')['rows']
                base=rows['uniform'];full=rows['calibrated'];fix=rows['fixed']
                assert all([r['seed'] for r in rows[m]]==[r['seed'] for r in base] for m in labels)
                diff=sum(r['success']-s['success'] for r,s in zip(full,fix,strict=True))
                total[0 if diff>0 else 1 if not diff else 2]+=1
                for m in labels:
                    c=counts[m]
                    if m in pick:
                        p=pick[m]['program']; c['slow_ge_2']+=p['slow']>=2
                    for r in rows[m]:
                        limit=r['steps']==(50 if task=='poke' else 100)
                        c['success']+=r['success']
                        c['episodes']+=1
                        c['at_limit']+=limit
                        c['limit_success']+=limit and r['success']
                        c['no_F']+='F' not in [x[0] for x in r['notes']]
                        if m in pick:
                            later=len(p['ops'])>len(r['notes'])
                            c['unfinished_tail']+=later
                            c['tail_success']+=later and r['success']
            assert len(centres)==1 and stat['g1_includes_founder']==24
            output[task]=dict(origins=stat,variants_without_elites=len(unique),final_unique=len(selected),commands=ops,counts=counts)
    assert total==[59,11,2]
    output['wins_ties_losses_vs_fixed']=total
    for m,n in [('uniform',6976),('fixed',7968),('calibrated',8155)]:
        assert sum(output[t]['counts'][m]['success'] for t in ('peg','tool','poke'))==n
    return output
if __name__=='__main__':print(json.dumps(scan(),indent=2))

