"""Typed synthesis of route edits, with an optional second optimization stage."""
from methods import *
import os,sys,time,statistics,contextlib
from inference import predict,model,MODEL_SHA
from collections import Counter
from pathlib import Path
SOURCES=('random','blind','score','trace')
ROUTES=['ASC'+route+'P'+'W'*d+'F'+'W'*f for route in ('','A','H','AH') for d in range(3) for f in range(2)]
START='ASCPFW'
R=6
GOAL={'peg':'Insert the horizontal peg into a side-facing hole. Keep holding it at the end.',
      'tool':'Use a long L-shaped hook to retrieve a cube. Move the hook beyond the cube before pulling. Never touch the cube with your fingers.'}
def identifiers(t,i):
    base=(35000000 if t=='peg' else 36000000)
    return [list(range(z,z+n)) for z,n in [(base+i*100,8),(base+i*100+20,8),(base+100000,64)]]
def prompt(t,mode,observations):
    lines=[]
    for ops,rr in observations.items():
        info=ops
        if mode in ('score','trace'):info+=f" successes {sum(int(r['success']) for r in rr)}/8"
        if mode=='trace':
            failed=[r for r in rr if not r['success']]
            vals=[(n[1],n[2],n[3]) for x in failed for n in x['notes'] if n[0]=='P']
            info+=f" failed {len(failed)}, at 100 ticks {sum(r['steps']==100 for r in failed)}"
            if vals:
                w,y,z=[round(statistics.median(a),1) for a in zip(*vals)]
                info+=f", approach median opening {w} mm, signed error ({y}, {z}) mm"
            else:info+=", no failure with an observed approach"
        lines.append(info)
    body=('You are programming a robot with a parallel gripper. '+GOAL[t]+
      ' Pick a new route to maximize successes. The initial ASC moves above the object, descends and closes. '
      'After C, A lifts over the source and H transfers above the destination. P moves to the contact gate. '
      'W pauses for three ticks. F drives the working stroke. Long programs can exhaust the 100 tick clock. '
      'Return only a new legal action string. Previously tried routes:\n'+'\n'.join(lines))
    return '<|im_start|>system\nWrite an executable robot motion program.<|im_end|>\n<|im_start|>user\n'+body+'<|im_end|>\n<|im_start|>assistant\n'
def tune(t,p):
    return [p]+[replace(p,**{k:getattr(p,k)+s*d}) for k,d in zip(AXES,STEP[t]) for s in (-1,1)]
def train(w,t,i,sock,folder):
    path=folder/f'policy-{t}-{i}.json.gz'
    if path.exists():
        assert read(path)['stamp']==stamp()
        return
    train,local,unused=identifiers(t,i)
    base=center(t,Program('ASCPF'),True)
    cache={}
    def run(p,ids):
        for seed in ids:
            if (p,seed) not in cache:cache[p,seed]=normalized(w.episode(p,seed))
        return [cache[p,seed] for seed in ids]
    def cand(ops):return replace(base,ops=ops)
    tic=time.monotonic()
    data={}
    for name in SOURCES:
        obs={START:run(cand(START),train)}
        calls=[]
        for j in range(4):
            options=[p for p in ROUTES if p not in obs]
            seed=(482017 if t=='peg' else 582017)+i*10+j
            if name=='random':
                ops=random.Random(seed).choice(options)
            else:
                feedback={k:public([rows])[0] for k,rows in obs.items()}
                msg=prompt(t,name,feedback)
                record=predict(sock,msg,options,seed)
                calls.append(record)
                ops=record['output']
                if ops not in options:
                    # A rejected model call is charged. It supplies no extra evidence.
                    ops=START
            rows=run(cand(ops),train)
            if ops not in obs:obs[ops]=rows
        chosen=max(obs,key=lambda k:fitness(obs[k]))
        probe=tune(t,cand(chosen))
        rows=[run(p,local) for p in probe]
        winner=max(range(7),key=lambda j:fitness(rows[j]))
        data[name]=dict(calls=calls,tried=obs,chosen=chosen,probe=[p.json() for p in probe],
                        local=rows,winner=winner)
    save(path,dict(t=t,i=i,stamp=stamp(),sha=MODEL_SHA,arms=data,real=len(cache),seconds=time.monotonic()-tic))
    print('train',t,i,len(cache),round(time.monotonic()-tic,2),flush=True)

def seal(folder):
    lock={}
    for t in TASKS:
        for i in range(R):
            b=read(folder/f'policy-{t}-{i}.json.gz')
            for name,a in b['arms'].items():
                for j,k in enumerate([0,a['winner']]):
                    lock[f'{t}-{i}-{name}-{j}']=a['probe'][k]
    f=folder/'routes-lock.json'
    if not f.exists():save(f,lock)
    assert read(f)==lock
    return hashlib.sha256(f.read_bytes()).hexdigest()

def tests(w,t,idx,n,folder):
    path=folder/'routes-lock.json'
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    assert os.environ['ROUTES_LOCK']==sha
    lock=read(path)
    programs={k:Program(**v) for k,v in lock.items() if k.startswith(t+'-')}
    bank=list(dict.fromkeys(programs.values()))
    for s in identifiers(t,0)[2][idx::n]:
        file=folder/f'route-{t}-{s}.json.gz'
        if file.exists():
            assert read(file)['lock']==sha
            continue
        tic=time.monotonic()
        bankrows=[normalized(w.episode(p,s)) for p in bank]
        save(file,dict(t=t,seed=s,lock=sha,rows=bankrows,bank=[p.json() for p in bank],
                       assign={name:bank.index(p) for name,p in programs.items()},seconds=time.monotonic()-tic))
        print(t,s,len(bank),flush=True)
def worker(phase,rank,n,folder,sock=None):
    from world import World
    import logging
    logging.getLogger('mani_skill').setLevel(logging.ERROR)
    for task in TASKS:
        w=World(task)
        try:
            if phase=='propose':
                for i in range(rank,R,n):train(w,task,i,sock,folder)
            else:tests(w,task,rank,n,folder)
        finally:w.close()
if __name__=='__main__':
    stage=sys.argv[1]
    if stage=='seal':print(seal(Path(sys.argv[2])))
    elif stage=='sample':
        with model(sys.argv[2],sys.argv[3],'private-llama') as sock:
            # Server and clients communicate through a local Unix socket.
            import subprocess as sp
            n=int(sys.argv[4]);assert 1<=n<=4
            children=[sp.Popen([sys.executable,'-Bu',__file__,'propose',str(i),str(n),sys.argv[5],str(sock)]) for i in range(n)]
            assert [x.wait() for x in children]==[0]*n
    else:
        assert stage in ('propose','test')
        worker(stage,int(sys.argv[2]),int(sys.argv[3]),Path(sys.argv[4]),sys.argv[5] if stage=='propose' else None)

