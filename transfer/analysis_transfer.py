"""Read-only extraction and statistical analysis from the transfer study."""
import sys,csv,json,math,zipfile,gzip,io,hashlib
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
import series as run
from library import D,Skill,extract,asdict,load
R=run.R
N=96
B=20000

def batch(z,k):
    b=z.read(k)
    return json.loads(gzip.decompress(b) if k.endswith('.gz') else b)

def check_row(x,s):
    assert x['seed']==s and type(x['success'])==bool
    assert x['trace']==[] and 0<=x['distance']<3000 and 0<=x['angle']<=math.pi+1e-6
    assert 10<=x['steps']<=200 and 0<=x['ik']<=12
    if abs(x['distance']-5)>1e-5 and abs(x['angle']-.2)>1e-6:
        assert x['success']==(x['distance']<=5 and x['angle']<=.2)
    assert abs(np.linalg.norm(x['relative'][:3])-x['distance'])<.003
    assert abs(x['relative'][3]-x['angle']*1000)<.002
    assert x['steps']==(10 if x['vision'] else 206-x['notes'][-1][-1])

def derivation(z):
    s=run.signature()
    assert s=='b7a5ce7f34a569ca56ecda47758d8da6a91bca309541f47faeadbfaad180125a'
    assert json.loads((D/'skills.json').read_bytes())==extract()
    expected={};dur=0;used=0;lines=[];covered=set()
    for i in range(R):
        rec=batch(z,f'train-{i:02}.json.gz')
        assert rec['sig']==s and rec['block']==i
        dur+=rec['seconds']
        seen={}
        for pp,x in rec['cases']:
            check_row(x,x['seed'])
            covered.add(x['seed'])
            key=Skill(**pp),x['seed']
            assert key not in seen
            seen[key]=x
        used+=len(seen)
        rebuilt=run.trial(i,lambda p,j:seen.pop((p,j)))
        assert not seen and all(run.pack(rebuilt[k])==run.pack(rec[k]) for k in rebuilt)
        expected.update(rebuilt['chosen'])
        for name,value in rebuilt['history'].items():
            for g,h in enumerate(value):
                prog=Skill(**h['incumbent'])
                lines.append([i,name,20*(g+1),h['ranks'][h['winner']][0],h['validation'][0],h['best'][0],
                              prog.ops,prog.slow,prog.grasp])
    for i in range(R):expected[f'{i:02}/off/3']=dict(expected[f'{i:02}/library/3'],servo=False)
    expected['single/on']=asdict(Skill('ASCAHPF',0))
    expected['single/off']=asdict(Skill('ASCAHPF',0,servo=False))
    obj=dict(sig=s,choices=expected)
    assert len(expected)==210 and run.pack(obj)==z.read('locked.json')
    assert len(covered)==16*(16+8) and (max(covered)<43000000)
    return expected,dict(train_queries=R*3*80,train_calls=used,train_seconds=round(dur,4)),lines

def bootstrap(out):
    rng=np.random.default_rng(271242)
    p=rng.multinomial(R,np.full(R,1/R),B)
    q=rng.multinomial(N,np.full(N,1/N),B)
    def paired(a,b):
        # Average the four checkpoint indicators within a cell before resampling.
        d=a-b
        rep=((p@d)*q).sum(axis=1)/d.size
        return dict(pp=float(100*d.mean()),interval=(100*np.quantile(rep,[.025,.975])).tolist(),
                    better=int((d>0).sum()),worse=int((d<0).sum()))
    report={}
    for n,m in [('library','cold'),('library','span'),('span','cold')]:
        diff={str(20*(i+1)):paired(out[n][i],out[m][i]) for i in range(4)}
        diff['average']=paired(out[n].mean(axis=0),out[m].mean(axis=0))
        report[n+'-'+m]=diff
    report['feedback']=paired(out['library'][3],out['off'][3])
    report['fixed_feedback']=paired(out['single'][3],out['fixedoff'][3])
    return report

def dev():
    n=0
    with zipfile.ZipFile(D/'development.zip') as z:
        assert z.testzip() is None
        for k,size in [('trial0',25),('capture',32),*[(f't1{i}',48) for i in range(4)]]:
            obs=[json.loads(l)['r'] for l in z.read(k+'.jsonl').splitlines()]
            assert len(obs)==size and len({x['seed'] for x in obs})==size
            assert all(41000000<=x['seed']<41000200 for x in obs)
            n+=size
    return n

def calc(archive):
    with zipfile.ZipFile(archive) as z:
        assert len(set(z.namelist()))==len(z.namelist())==117 and z.testzip() is None
        choices,counts,vl=derivation(z)
        digest=run.sha(z.read('locked.json'))
        assert digest==(D/'selection.txt').read_text().strip()
        bank=list(dict.fromkeys(Skill(**x) for x in choices.values()))
        runs={k:np.zeros((4,R,N),dtype='i8') for k in run.STAGES+('off','single','fixedoff')}
        tests=[];cases={};diag=defaultdict(Counter);sig=run.signature()
        timing=Counter()
        for stage,n in [('test',96),('repeat',4)]:
            order=bank if stage=='test' else bank[::-1]
            for j in range(n):
                r=batch(z,f'{stage}-{j:02}.json.gz')
                assert r['lock']==digest and r['sig']==sig and r['seed']==43000000+j
                assert [Skill(**p) for p in r['bank']]==order
                assert r['assign']=={k:order.index(Skill(**a)) for k,a in choices.items()}
                timing[stage]+=r['seconds']
                for prog,x in zip(order,r['rows'],strict=True):
                    check_row(x,r['seed'])
                    if stage=='repeat':assert x==cases[j,prog]
                    else:cases[j,prog]=x
                if stage!='test':continue
                for key,prog in choices.items():
                    k=Skill(**prog)
                    row=cases[j,k]
                    if key.startswith('single/'):
                        g=3;name='single' if key=='single/on' else 'fixedoff'
                        runs[name][g,:,j]=int(row['success']);i=-1
                    else:
                        i,name,g=key.split('/');i=int(i);g=int(g)
                        runs[name][g,i,j]=int(row['success'])
                    tests.append([i,name,(g+1)*20 if i>=0 else 0,row['seed'],int(row['success']),row['distance'],
                                  row['angle'],row['steps'],k.ops,k.slow,k.grasp,int(k.servo)])
                    if g==3:
                        d=diag[name]
                        d.update(n=1,success=int(row['success']),ik=int(row['ik']>0),unseen=int(bool(row['vision'])),
                                 uncorrected=int(any(n[0]=='servo' and n[1] is None for n in row['notes'])),
                                 deadline=int(row['steps']>=200))
            counts.update({stage+'_queries':len(choices)*n,stage+'_calls':len(bank)*n,stage+'_seconds':round(timing[stage],4)})
        curves={m:[int(x.sum()) for x in runs[m]] for m in run.STAGES}
        effects=bootstrap(runs)
        examples={}
        for i in range(R):
            k=Skill(**choices[f'{i:02}/library/3'])
            for j in range(N):
                x=cases[j,k]
                label='success' if x['success'] else 'failure'
                examples.setdefault(label,dict(block=i,scene=x['seed'],skill=asdict(k),result=x))
        assert set(examples)=={'success','failure'}
    from timing_eval import compute
    with zipfile.ZipFile(archive) as z:timing_results,control_rows=compute(z,choices)
    counts.update(development=dev(),timing_calls=960,timing_queries=1632)
    counts['physical_total']=counts['development']+sum(counts[x+'_calls'] for x in ('train','test','repeat','timing'))
    previous=json.loads((D.parent/'matched/tables/ledger.json').read_bytes())['metered_simulator_executions']
    return dict(signature=run.signature(),selection=digest,counts=counts,distinct_test_programs=len(bank),
                study_total=previous+counts['physical_total'],cells=R*N,curves=curves,contrasts=effects,
                final=diag,examples=examples,timing=timing_results),{'timing':control_rows,'validation':[['block','method','budget','train_of_4','valid_of_8','best_of_8','ops','slow','grasp'],*vl],
                'test':[['block','method','budget','scene','success','distance_mm','angle_rad','ticks','ops','slow','grasp','servo'],*tests]}

def write(result,tables,out):
    out.mkdir(exist_ok=True,parents=True)
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n')
    for name,rows in tables.items():
        with (out/(name+'.csv')).open('w',newline='',encoding='utf8') as f:csv.writer(f).writerows(rows)
def compare(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k,v in a.items():compare(v,b[k])
    elif isinstance(a,list):
        for x,y in zip(a,b,strict=True):compare(x,y)
    elif isinstance(a,float):assert abs(a-b)<1e-8
    else:assert a==b
if __name__=='__main__':
    assert __debug__
    r,t=calc(D/'observations.zip')
    if len(sys.argv)==2:write(r,t,Path(sys.argv[1]))
    else:
        compare(r,json.loads((D/'tables/results.json').read_bytes()))
        for key,v in t.items():
            with (D/'tables'/(key+'.csv')).open(encoding='utf8',newline='')as f:
                for x,y in zip(csv.reader(f),v,strict=True):assert x==['' if item is None else str(item) for item in y],(key,x,y)
    print('Verified evolution, all 192 checkpoints, 96 test configurations and four reversed repeats.')
    print(r['counts'],r['curves'],r['study_total'])
    print('Library minus Cold, average checkpoints',r['contrasts']['library-cold']['average'])

