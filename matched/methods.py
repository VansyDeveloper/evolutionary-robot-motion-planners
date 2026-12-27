"""Counterfactual searches. Single process per worker, no shared optimizer state."""
from pathlib import Path
import sys, random, itertools, hashlib
from dataclasses import replace
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'study'),str(ROOT/'experiment')]
import evolution
from design import initial, public, normalized, read, save, next_generation
from evolution import fitness, mutate, Program
from calibration import calibrate, center, chain, AXES, STEP

TASKS=('peg','tool')
N=12
NAMES=('uniform','calibrated','warm','random','pairs','angles','free','guided','relaxed')
PLANES=((0,1),(0,2),(1,2))
BANK=ROOT/'study/bank'
CUBE=tuple(d for d in itertools.product((-1,0,1),repeat=3) if any(d))
BASE={'peg':31000000,'tool':32000000}
def seeds(t,i):
    assert 0<=i<N
    a=BASE[t]+i*1000
    return [[a+j*10+k for k in range(8)] for j in range(8)],list(range(a+500,a+532))
def test_seeds(t):
    return list(range(BASE[t]+100000,BASE[t]+100128))
def stamp():
    h=hashlib.sha256()
    paths=[HERE/x for x in ('PROTOCOL.md','methods.py','run_series.py')]+[ROOT/'study'/x for x in ('program.py','design.py','evolution.py','vision.py','robot.py','world.py','requirements.txt')]+[ROOT/'experiment/calibration.py']
    paths+=[BANK/f'{t}-{k:03}.json' for t in TASKS for k in range(8*N)]
    for p in paths:
        h.update(p.name.encode()+b'\0'+p.read_bytes().replace(b'\r\n',b'\n')+b'\0')
    return h.hexdigest()

def relax(trace):
    seq=''.join(n[0] for n in trace)
    c=seq.find('C')
    if c<0 or trace[c][1]<10 or not seq.startswith("AS"):return 'acquire'
    p=seq.find('P',c)
    if p<0 or trace[p][1]<10 or trace[p][1]>65:return 'carry'
    f=seq.find('F',p)
    if f<0 or max(map(abs, trace[p][2:]))>3:return 'contact'
    if any(o in 'ROASH' for o in seq[f+1:]):return 'exit'
    return 'contact'

def vectors(name,i,g):
    rng=random.Random(670100+100*i+g)
    if name=='random':
        return rng.sample(CUBE,6)
    if name in ('angles','pairs'):
        # Same first direction and marginal law in each plane. The second
        # direction flips both signs (opposite) or exactly one (orthogonal).
        result=[]
        for a,b in PLANES:
            d=[0,0,0]
            d[a]=rng.choice((-1,1));d[b]=rng.choice((-1,1))
            result.append(tuple(d))
            j=rng.choice((a,b))
            d[j]*=-1
            if name=='pairs':d[a+b-j]*=-1
            result.append(tuple(d))
        return result
    return [tuple(s if k==j else 0 for k in range(3)) for j in range(3) for s in (-1,1)]

def around(c,elite,parent,idx,task,i,g,name):
    kids=[elite]
    tags=[[idx,'elite']]
    def add(p,label,*more):
        if p not in kids and len(kids)<8:
            kids.append(p);tags.append([parent,label,*more])
    add(c,'center')
    if name=='warm':
        rng=random.Random(3017+100*i+g)
        for _ in range(500):
            # Uniform does not use traces. Mutate the unevaluated centre.
            p,label=mutate(c,[],'uniform',rng)
            add(p,'warm',label)
            if len(kids)==8:break
    else:
        for d in vectors(name,i,g):
            values=[getattr(c,k)+s*z for k,s,z in zip(AXES,STEP[task],d)]
            if all(abs(v)<=b for v,b in zip(values,(25,20,22))):
                add(replace(c,**dict(zip(AXES,values))),'probe',list(d))
        if name=='free':
            if len(c.ops)<14:
                j=c.ops.find('F',c.ops.find('P',c.ops.index('ASC')+3)+1)
                add(replace(c,ops=c.ops[:j]+'W'+c.ops[j:]),'dwell')
            for k in (-1,1,-2,2,-3,3):
                if abs(c.slow+k)<=6:add(replace(c,slow=c.slow+k),'tempo',k)
        else:
            if task=='peg':add(replace(c,ops=c.ops.replace('PWF','PWWF')),'dwell')
            else:add(replace(c,slow=-1),'timing')
            add(replace(c,slow=c.slow-2),'faster')
    assert len(kids)==len(set(kids))==8
    return kids,tags

def advance(name,t,i,g,pop,rows):
    data=public(rows)
    if name=='uniform' or (name=='warm' and g>0):
        return next_generation(pop,data,'uniform',i,g,[])
    if name=='guided':
        return next_generation(pop,data,'guided',i,g,[])
    if name=='relaxed':
        with patch.object(evolution,'diagnose',relax):
            return next_generation(pop,data,'guided',i,g,[])
    if name=='calibrated':return calibrate(t,i,g,pop,data)
    order=sorted(range(len(pop)),key=lambda j:fitness(data[j]),reverse=True)
    j=next(j for j in order if chain(pop[j]))
    c=pop[j] if name=='free' else center(t,pop[j],g==0)
    return around(c,pop[order[0]],j,order[0],t,i,g,name)

def start(t,i):
    return initial(t,i,BANK),[[i*8+k,'qwen'] for k in range(8)]

def best(history):
    g=max(range(len(history)),key=lambda j:fitness(history[j]['val']))
    r=history[g]
    return {'g':g,'p':r['pop'][r['winner']],'val':list(fitness(r['val']))}

