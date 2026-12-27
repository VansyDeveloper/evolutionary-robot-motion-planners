"""Choose and recapture illustrative cases after all test observations are sealed.

Use the first full-stroke disagreement in trial and scene order per direction.
If no such pair exists, use the first joint success for the forward illustration
and the first calibrated miss for the reverse one. Save the actual outcomes.
"""
from pathlib import Path
import sys
from experiment import N,TASKS,read,save,splits


def complete(row):
    ops="".join(n[0] for n in row['notes'])
    c=ops.find("C")
    gate=ops.find('P',c+1)
    return c>=0 and gate>c and ops.find("F",gate+1)>gate and row['steps']>=30


def select(t,load):
    winners={}
    fallback={}
    for i in range(N):
        name=f'{t}-{i:02}-test.json.gz'
        r=load(name)
        for a,b in zip(r['rows']['uniform'],r['rows']['calibrated'],strict=True):
            assert a['seed']==b['seed'] and b['seed'] in splits(t,i)['test']
            if not all(map(complete,(a,b))):continue
            key='win' if b['success'] else 'miss'
            pair=(name,i,{m:(r['programs'][m],z) for m,z in [('uniform',a),('calibrated',b)]})
            fallback.setdefault(key,pair)
            if a['success']!=b['success']:winners.setdefault(key,pair)
        if len(winners)==2:break
    for k,v in fallback.items():winners.setdefault(k,v)
    assert 'win' in winners
    return winners


def run(root):
    from capture import Recorder
    out=Path('film/raw')
    out.mkdir(exist_ok=True,parents=True)
    records=[]
    assert len(list(root.glob('*-test.json.gz')))==N*len(TASKS)
    for t in TASKS:
        clips=select(t,lambda name:read(root/name))
        w=Recorder(t)
        try:
            for outcome,pair in sorted(clips.items(),reverse=True):
                name,i,duo=pair
                for m,(p,row) in duo.items():
                    label=f'{t}-{outcome}-{m}'
                    w.record(out/label,Path('runs')/name,p,row)
                    records.append(dict(name=label,file=name,method=m,trial=i,task=t,
                         seed=row['seed'],success=row['success'],ticks=row['steps'],program=p))
        finally:w.close()
    save(out/'index.json',records)


if __name__=='__main__':run(Path(sys.argv[-1]) if len(sys.argv)>1 else Path('runs'))
