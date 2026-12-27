"""Paired inference, scene and run sensitivity, search curves, and contact failures."""
from audit import get,verify
from methods import *
import numpy as np
import json,csv
from collections import Counter
from itertools import chain as flatten

ALL=NAMES+('fixed',)
CONTRASTS=(('calibrated','random'),('pairs','angles'),('calibrated','uniform'),
           ('calibrated','fixed'),('calibrated','warm'),('warm','uniform'),
           ('random','fixed'),('calibrated','free'),('relaxed','guided'))

def summarize(a):
    return dict(mean=float(a.mean()),n=int(a.sum()),cells=int(a.size))

def ci(matrix,p,q):
    # p and q are multinomial multiplicities from independently resampled
    # rows and columns. The same weights pair all method observations.
    draws=((p@matrix)*q).sum(axis=1)/(p.shape[1]*q.shape[1])
    assert np.array_equal(draws[:101],np.einsum('ij,ik,jk->i',p[:101],q[:101],matrix,dtype=np.int64)/matrix.size)
    return draws

def contrast(d,draws):
    return dict(pp=100*float(d.mean()),interval=(100*np.quantile(draws,[.025,.975],method='linear')).tolist(),
                net=int(d.sum()),wins=int((d==1).sum()),losses=int((d==-1).sum()))
def diagnose(t,p,r):
    mark=Counter(episodes=1,success=int(r['success']),native=int(r['native']),limit=int(r['steps']==100),
                 no_stroke=int('F' not in [x[0] for x in r['notes']]),vision=int(bool(r['vision'])),
                 missing_tail=int(len(r['notes'])<len(p['ops'])),ticks=r['steps'])
    if r['success']:return mark
    if r['vision']:cat='perception'
    elif t=='tool' and r['direct']:cat='direct'
    elif t=='tool' and not r['tool_contact']:cat='no_contact'
    elif mark['no_stroke']:cat='no_attempt'
    else:cat='terminal'
    mark[cat+'_failure']=1
    return mark
def calc(folder):
    validation=[]
    totals=verify(folder)
    rng=np.random.default_rng(27122026)
    load=get(folder)
    locked=load('selection.json')
    dist={};df={};failures={};selection={};positions=[]
    for t in TASKS:
        X={m:np.empty((N,128),dtype=np.int64) for m in ALL}
        failures[t]={m:Counter() for m in ALL}
        selection[t]={}
        for i in range(N):
            seq=[load(f'{t}-{i:02}-{g}.json.gz') for g in range(8)]
            for m in ALL:
                scores=[sum(v['success'] for v in (b['arms'][m]['val'] if m!='fixed' else seq[1]['fixedval'])) for b in seq]
                for g,j in enumerate(scores):validation.append([t,i,m,96*(g+1),j,max(scores[:g+1])])
        for m in NAMES:
            picks=[locked['chosen'][f'{t}-{i:02}'][m] for i in range(N)]
            selection[t][m]=dict(unique=len(set(Program(**p['p']) for p in picks)),ops=dict(Counter(p['p']['ops'] for p in picks)),generations=[p['g'] for p in picks])
        for j,s in enumerate(test_seeds(t)):
            rec=load(f'test-{t}-{s}.json.gz')
            for m in ALL:
                for i in range(N):
                    key='fixed' if m=='fixed' else f'{i:02}-{m}'
                    k=rec['assign'][key]
                    row=rec['rows'][k]
                    X[m][i,j]=row['success']
                    if m!='fixed' or i==0:
                        failures[t][m].update(diagnose(t,rec['bank'][k],row))
                        positions.append([t,i if m!='fixed' else -1,m,s,int(row['success']),row['steps'],row['vision']])
        # Independently count successes without table weights.
        for m in ALL:
            assert failures[t][m]['success']==int(X[m].sum())//(N if m=='fixed' else 1)
        dist[t]=X
        p=rng.multinomial(N,np.ones(N)/N,20000)
        q=rng.multinomial(128,np.ones(128)/128,20000)
        df[t]={k:ci(X[k[0]]-X[k[1]],p,q) for k in CONTRASTS}
    out=dict(audit=totals,diagnostics=failures,selection=selection)
    for name in (*TASKS,'mean'):
        ts=TASKS if name=='mean' else (name,)
        rates={m:summarize(np.stack([dist[t][m] if m!='fixed' else dist[t][m][:1] for t in ts])) for m in ALL}
        effects={}
        for k in CONTRASTS:
            d=np.stack([dist[t][k[0]]-dist[t][k[1]] for t in ts])
            a=contrast(d,np.mean([df[t][k] for t in ts],axis=0))
            a.update(drop_one_run=[100*float(np.delete(d,i,axis=1).mean()) for i in range(N)])
            assert abs(a['pp']-100*(rates[k[0]]['mean']-rates[k[1]]['mean']))<1e-9
            effects['-'.join(k)]=a
        out[name]=dict(rates=rates,effects=effects)
    return out,validation,positions

def write(folder,outdir):
    tab,validation,positions=calc(folder)
    outdir.mkdir(parents=True,exist_ok=True)
    (outdir/'results.json').write_text(json.dumps(tab,indent=2)+'\n',encoding='utf8')
    for f,head,rows in [('validation','task,run,method,budget,current,best',validation),
                        ('test','task,run,method,seed,success,ticks,vision',positions)]:
        with (outdir/(f+'.csv')).open('w',encoding='utf8',newline='') as z:
            w=csv.writer(z);w.writerow(head.split(','));w.writerows(rows)
    for t in (*TASKS,'mean'):
        print(t,{m:round(r['mean']*100,2) for m,r in tab[t]['rates'].items()})
        for k,r in tab[t]['effects'].items():print(k,round(r['pp'],3),[round(x,3) for x in r['interval']])
if __name__=='__main__':
    assert __debug__
    write(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'records.zip',Path(sys.argv[2]) if len(sys.argv)>2 else HERE/'tables')

