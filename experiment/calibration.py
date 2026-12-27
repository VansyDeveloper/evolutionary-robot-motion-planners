"""An evolutionary contact search within the unmodified V2 instruction language.

Repair the winning pick/approach/stroke chain, then straddle its grasp and
contact offsets. Only candidate code and public training fitness are used.
"""
from dataclasses import replace
from evolution import fitness

# (between C and P, between P and F, lateral, vertical, axial grasp, lift, extra ticks).
# Fixed by the development study. This is a task-dependent engineering prior.
PRIOR={'peg':('','W',1,4,7,0,2),
       'tool':('AH','',-3,1,8,10,0),
       'poke':('','',-2,0,0,0,0)}
# Steps of the two opposite probes. All offsets are integer millimetres.
STEP={'peg':(1,1,3),'tool':(3,3,2),'poke':(3,3,4)}
AXES=('y','z','grasp')


def chain(p):
    a=p.ops.find('ASC')
    b=p.ops.find('P',a+3)
    c=p.ops.find('F',b+1)
    if a<0 or b<0 or c<0:return None
    return p.ops[a:a+3],p.ops[b],p.ops[c]


def center(task,p,first):
    route,dwell,y,z,grasp,lift,slow=PRIOR[task]
    pick,gate,stroke=chain(p)
    # Subsequent centres carry forward successful displacements, shrinking back
    # to at most one probe step from the nominal setting along each axis.
    def project(x,x0,d):
        return x0 if first else max(x0-d,min(x0+d,x))
    shifts={f:project(getattr(p,f),v,d) for f,v,d in zip(AXES,(y,z,grasp),STEP[task])}
    return replace(p,ops=pick+route+gate+dwell+stroke,lift=lift,slow=slow,**shifts)


def calibrate(task,trial,g,pop,rows):
    """Retain the elite, repair a feasible parent, then generate opposite interventions."""
    order=sorted(range(len(pop)),key=lambda j:fitness(rows[j]),reverse=True)
    elite=order[0]
    parent=next(j for j in order if chain(pop[j]))
    c=center(task,pop[parent],g==0)
    kids=[pop[elite]]
    links=[[elite,'elite']]
    def insert(p,label,*extra):
        if p not in kids and len(kids)<8:
            kids.append(p)
            links.append([parent,label,*extra])
    insert(c,'center')
    for f,step in zip(AXES,STEP[task]):
        for sign in (-1,1):
            delta=sign*step
            insert(replace(c,**{f:getattr(c,f)+delta}),'probe',f,delta)
    # When an elite is already in the block, spend the spare slot on timing.
    if task=='peg':
        insert(replace(c,ops=c.ops.replace('PWF','PWWF')),'dwell')
    elif task=='tool':
        insert(replace(c,slow=-1),'timing')
    else:
        insert(replace(c,ops=c.ops.replace('CP','CAP')),'lift')
    insert(replace(c,slow=c.slow-2),'faster')
    assert len(kids)==len(set(kids))==8
    return kids,links
