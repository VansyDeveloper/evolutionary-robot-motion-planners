"""Evolutionary program search. Only scalar fitness and public motor traces enter."""
from collections import Counter
from dataclasses import replace
from pathlib import Path
import json
import random
import statistics
from program import Program

METHODS = ('uniform','local','guided')
SITES = ('acquire','carry','contact','exit')


def seed_programs(task,trial,size,folder="seeds"):
    bank=[]
    for i in range(trial*8,trial*8+size):
        item=json.loads((Path(folder)/f"{task}-{i:02}.json").read_text())
        if item['task']!=task:
            raise ValueError("wrong seed bank")
        bank.append(Program(item['ops'],item['y'],item['z']))
    return bank


def fitness(rows):
    return (sum(int(r["success"]) for r in rows),
            round(sum(r["progress"] for r in rows),5),
            -sum(r["steps"] for r in rows))


def diagnose(trace):
    # First violated manipulation contract using encoder widths in mm.
    seq=''.join(n[0] for n in trace)
    c=seq.find("C")
    if c<0 or trace[c][1]<10 or not seq.startswith("AS"):
        return "acquire"
    p=seq.find("P",c)
    if p<0 or "H" not in seq[c:p] or trace[p][1]<10 or trace[p][1]>65:
        return "carry"
    f=seq.find("F",p)
    if f<0 or max(map(abs, trace[p][2:]))>3:
        return "contact"
    if any(o in "ROASH" for o in seq[f+1:]):
        return "exit"
    return "contact"


def change(p, field, delta, limit):
    value=max(-limit,min(limit,getattr(p,field)+round(delta)))
    return replace(p,**{field:value})


def mutate(p,rows,method,rng):
    failures=[r['notes'] for r in rows if not r['success'] and r['notes']]
    if method=="uniform" or not failures or rng.random()<.20:
        site=rng.choice(SITES)
    else:
        site=Counter(diagnose(x) for x in failures).most_common(1)[0][0]
    ops=p.ops
    u=rng.random()
    c=ops.find("C")
    if u<.12:  # syntax exploration, including deletion and reordering
        i=rng.randrange(len(ops))
        j=rng.randrange(len(ops))
        if i>j:
            i,j=j,i
        if rng.random()<.5 and len(ops)>2:
            ops=ops[:i]+ops[i+1:]
        else:
            ops=ops[:i]+ops[i:j+1][::-1]+ops[j+1:]
        return replace(p,ops=ops),"syntax"
    if site=="acquire":
        if u<.57 and "ASC" in ops:
            child=replace(p,ops=ops[ops.index("ASC"):])
        elif u<.80:
            child=change(p,"grasp",rng.choice([-9,-5,4,8]),22)
        else:
            child=replace(p,retry=not p.retry)
    elif site=="carry":
        i=c+1
        if u<.65:
            j=ops.find("P",i)
            if j<0:
                j=ops.find("F",i)
            if j<0:
                j=len(ops)
            inserted="A" if "A" not in ops[i:j] else "H"
            at=i if inserted=="A" else j
            child=replace(p,ops=(ops[:at]+inserted+ops[at:])[:14])
        elif u<.8:
            child=change(p,"lift",rng.choice([-25,20]),55)
        else:
            child=change(p,"slow",rng.choice([-2,-1,1]),6)
    elif site=="exit":
        i=ops.find("F",c+1)
        if i>=0 and u<.86:
            child=replace(p,ops=ops[:i+1])
        else:
            child=replace(p,ops=ops[:-1] or "W")
    elif u<.24:
        child=replace(p,servo=not p.servo)
    elif u<.34:
        i=ops.find('F',c+1)
        insert="P" if "P" not in ops[c+1:] else "W"
        child=replace(p,ops=(ops[:i]+insert+ops[i:])[:14])
    else:
        # Keep step magnitudes and local site selection in the ablation.
        # Only the guided arm uses the signs of the observed residuals.
        residuals=[n[2:] for trace in failures for n in trace if n[0]=="P"]
        if not residuals or method=="uniform":
            dy,dz=rng.sample([-6,-3,-1,1,3,6],2)
        else:
            dy,dz=[statistics.median(v) for v in zip(*residuals)]
            sy,sz=rng.choice((-1,1)),rng.choice((-1,1))
            if method=="local":
                dy,dz=sy*abs(dy),sz*abs(dz)
        scale=rng.choice([.65,1,1.35])
        child=change(p,"y",scale*dy+rng.randint(-1,1),25)
        child=change(child,"z",scale*dz+rng.randint(-1,1),20)
    return child,site


def breed(pop,results,method,trial,generation):
    rng=random.Random(3017+100*trial+generation)
    ranked=sorted(range(len(pop)),key=lambda i:fitness(results[i]),reverse=True)
    kids=[pop[ranked[0]]]
    lineage=[(ranked[0],"elite")]
    for attempt in range(500):
        parent=rng.choices(ranked[:3],[.58,.27,.15])[0]
        child,site=mutate(pop[parent],results[parent],method,rng)
        if child not in kids:
            kids.append(child)
            lineage.append((parent,site))
        if len(kids)==len(pop):
            return kids,lineage
    raise RuntimeError("diversity exhausted")

