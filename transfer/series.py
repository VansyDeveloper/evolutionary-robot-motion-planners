"""Reproducible searches, a pre-test selection commitment, and paired transfer evaluations."""
from library import D,Skill,asdict,start,edit
from dataclasses import replace
from pathlib import Path
import sys,os,json,gzip,time,hashlib
from collections import OrderedDict
R=16
STAGES=('library','cold','span')
FILES=['PROTOCOL.md','skills.json','library.py','align.py','policy.py','sim.py','series.py',
       '../study/vision.py','../study/robot.py','../study/world.py','../study/program.py','../study/requirements.txt']
def signature():
    h=hashlib.sha256()
    for f in FILES:h.update(f.encode()+b'\0'+(D/f).read_bytes().replace(b'\r\n',b'\n')+b'\0')
    return h.hexdigest()
def pack(x):return (json.dumps(x,separators=(',',':'),allow_nan=False)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    b=p.read_bytes()
    return json.loads(gzip.decompress(b) if p.suffix=='.gz' else b)
def save(p,x):
    if p.exists():raise FileExistsError(p)
    b=pack(x)
    q=p.with_suffix('.partial')
    q.write_bytes(gzip.compress(b,compresslevel=5,mtime=0) if p.suffix=='.gz' else b)
    os.replace(q,p)
def rank(rows):
    return (sum(x['success'] for x in rows),-round(sum(x['distance'] for x in rows),5),-sum(x['steps'] for x in rows))
def trial(i,run):
    cache={};log={};keys={}
    def evaluate(p,ids):
        for seed in ids:
            if (p,seed) not in cache:cache[p,seed]=run(p,seed)
        return rank([cache[p,s] for s in ids])
    for name in STAGES:
        pop=start(name,i); history=[];champ=None
        for g in range(4):
            base=42000000+i*100
            ranks=[evaluate(k,range(base+10*g,base+10*g+4)) for k in pop]
            j=max(range(3),key=ranks.__getitem__)
            val=evaluate(pop[j],range(base+50,base+58))
            if champ is None or val>champ[0]:champ=(val,pop[j])
            key=f'{i:02}/{name}/{g}'
            keys[key]=asdict(champ[1])
            history.append(dict(pop=[asdict(p) for p in pop],ranks=ranks,winner=j,validation=val,best=champ[0],incumbent=keys[key]))
            pop=edit(pop[j],i,g+1)
        log[name]=history
    return dict(block=i,history=log,chosen=keys,cases=[[asdict(p),r] for (p,s),r in cache.items()])
def seal(out):
    lock={};sig=signature()
    for i in range(R):
        rec=read(out/f'train-{i:02}.json.gz')
        assert rec['block']==i and rec['sig']==sig
        lookup={(Skill(**p),r['seed']):r for p,r in rec['cases']}
        redo=trial(i,lambda p,s:lookup.pop((p,s)))
        assert not lookup and all(pack(redo[k])==pack(rec[k]) for k in redo)
        lock.update(rec['chosen'])
    assert len(lock)==16*3*4
    for i in range(R):lock[f'{i:02}/off/3']=dict(lock[f'{i:02}/library/3'],servo=False)
    lock['single/on']=asdict(Skill('ASCAHPF',0))
    lock['single/off']=asdict(Skill('ASCAHPF',0,servo=False))
    data=dict(sig=sig,choices=lock)
    path=out/'locked.json'
    if not path.exists():save(path,data)
    assert pack(data)==path.read_bytes()
    print(sha(pack(data)))
def worker(stage,index,n,out):
    from sim import Plug
    import logging
    logging.getLogger('mani_skill').setLevel(logging.ERROR)
    sig=signature()
    assert sig==os.environ['PLUG_SIG']
    if stage!='train':
        file=out/'locked.json'
        digest=sha(file.read_bytes())
        assert digest==os.environ['PLUG_LOCK']
        lock=read(file)
        assert lock['sig']==sig
        entries={k:Skill(**x) for k,x in lock['choices'].items()}
        bank=list(dict.fromkeys(entries.values()))
        if stage=='repeat':bank.reverse()
        assign={k:bank.index(x) for k,x in entries.items()}
    env=Plug()
    try:
        for i in range(index,{'train':R,'test':96,'repeat':4}[stage],n):
            path=out/f'{stage}-{i:02}.json.gz'
            if path.exists():
                rec=read(path);assert rec['sig']==sig
                if stage!='train':assert rec['lock']==digest
                continue
            starttime=time.monotonic()
            if stage=='train':
                rec=trial(i,lambda p,s:env.trial(p.program(),s))
                used=len(rec['cases'])
            else:
                seed=43000000+i
                rows=[env.trial(k.program(),seed) for k in bank]
                rec=dict(seed=seed,lock=digest,bank=[asdict(k) for k in bank],assign=assign,rows=rows)
                used=len(rows)
            rec.update(sig=sig,seconds=round(time.monotonic()-starttime,4))
            save(path,rec)
            print(stage,index,i,used,rec['seconds'],flush=True)
    finally:env.close()
if __name__=='__main__':
    assert __debug__
    if sys.argv[1]=='stamp':print(signature())
    elif sys.argv[1]=='seal':seal(Path(sys.argv[2]))
    else:worker(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),Path(sys.argv[4]))

