"""Frozen four-arm design for the 2026 follow-up. No simulator imports."""
import gzip
import json
import random
import hashlib
from pathlib import Path
from dataclasses import replace
from evolution import breed,mutate,fitness
from program import Program

TASKS=('peg','tool','poke')
METHODS=('uniform','guided','paired','adaptive')
ROUTES=('','A','H','AH')
LABELS=('direct','lift','transfer','both')
N=24
BUDGET={'peg':100,'tool':100,'poke':50}
CORE=('robot.py','vision.py','world.py','program.py','evolution.py','generate.py','design.py','run.py')


def read(f):
    path=Path(f)
    if path.suffix=='.gz':
        return json.loads(gzip.decompress(path.read_bytes()))
    return json.loads(path.read_text(encoding="utf-8"))


def save(f,data):
    f=Path(f)
    f.parent.mkdir(parents=True,exist_ok=True)
    b=(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
    tmp=f.with_suffix('.tmp')
    tmp.write_bytes(gzip.compress(b,compresslevel=3,mtime=0) if f.suffix=='.gz' else b)
    tmp.replace(f)


def splits(task,trial,small=False):
    """IDs are disjoint by task. Test and diagnostic sets shared across trials."""
    b=(1+TASKS.index(task))*1000000 + (400000 if small else 0)
    assert 0<=trial<N
    tr=b+1000*trial
    g,n,v,t,k=(2,2,3,4,2) if small else (8,8,32,128,64)
    return dict(train=[list(range(tr+10*j,tr+10*j+n)) for j in range(g)],
                val=list(range(tr+500,tr+500+v)),test=list(range(b+100000,b+100000+t)),
                probe=list(range(b+200000,b+200000+k)),noise=list(range(b+100000,b+100000+k)))


def bank_files(task,trial,bank='bank'):
    return [Path(bank)/f'{task}-{trial*8+i:03}.json' for i in range(8)]


def initial(task,trial,bank='bank'):
    rows=[read(f) for f in bank_files(task,trial,bank)]
    assert all(r['task']==task for r in rows)
    pop=[Program(r['ops'],r['y'],r['z']) for r in rows]
    assert quartet(pop[0]) is not None
    return pop


def fingerprint(task,trial,bank='bank'):
    sha=hashlib.sha256()
    for path in [Path(f) for f in CORE]+bank_files(task,trial,bank):
        sha.update(path.name.encode()+b'\0'+path.read_bytes().replace(b'\r\n',b'\n')+b'\0')
    return sha.hexdigest()


def quartet(p):
    """Edit just the interval between first closure and the following approach."""
    a=p.ops.find('C')+1
    b=p.ops.find('P',a)
    if a==0 or b<0 or p.ops[a:b] not in ROUTES or 'F' not in p.ops[b:] or len(p.ops)-(b-a)>12:
        return None
    return [replace(p,ops=p.ops[:a]+route+p.ops[b:]) for route in ROUTES]


def probabilities(memory):
    # The common denominator (#scenes + 2) cancels on normalization.
    total=sum(memory)+4
    return [.20/4+.80*(x+1)/total for x in memory]


def updated(memory,rows,method,g):
    if g==0 or method not in ('adaptive','paired'):
        return tuple(memory)
    return tuple(n+sum(int(r['success']) for r in group) for n,group in zip(memory,rows[:4]))


def next_generation(pop,rows,method,trial,g,memory):
    if method in ('uniform','guided'):
        kids,lineage=breed(pop,rows,method,trial,g)
        return kids,[list(p) for p in lineage]
    assert method in ('paired','adaptive')
    rng=random.Random(3017+100*trial+g)
    ranking=sorted(range(len(pop)),key=lambda i:fitness(rows[i]),reverse=True)
    template=next(i for i in ranking if quartet(pop[i]))
    kids=quartet(pop[template])
    lineage=[[template,'factorial',i] for i in range(4)]
    if pop[ranking[0]] not in kids:
        kids.append(pop[ranking[0]])
        lineage.append([ranking[0],'elite'])
    # Identical sampler and RNG calls in the two treatments. Paired logs the
    # four-way scores too, but never uses them when assigning a new route.
    weights=probabilities(memory) if method=='adaptive' else [.25]*4
    for _ in range(1000):
        k=rng.choices(ranking[:3],weights=[.58,.27,.15])[0]
        child,site=mutate(pop[k],rows[k],'uniform',rng)
        choices=quartet(child)
        route=None
        if choices is not None:
            route=rng.choices(range(4),weights)[0]
            child=choices[route]
        if child not in kids:
            kids.append(child)
            lineage.append([k,site,route])
        if len(kids)==8:
            return kids,lineage
    raise RuntimeError("no distinct child in 1000 tries")


def public(rows):
    """Allow only scalar evaluation and the robot's own instruction traces."""
    return [[{k:r[k] for k in ('success','progress','steps','notes')} for r in row] for row in rows]


def compare_rows(rows,actual):
    assert [r['seed'] for r in rows]==[r['seed'] for r in actual]
    return [r['seed'] for r,a in zip(rows,actual,strict=True) if r!=a]


def normalized(r):
    # Wall time is measured by batch. Convert tuples and numpy scalars to JSON form.
    return json.loads(json.dumps({k:v for k,v in r.items() if k!='seconds'},allow_nan=False))

