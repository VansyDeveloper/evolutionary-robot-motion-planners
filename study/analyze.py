"""Primary contrasts are defined in evidence/transport-protocol.md. All other contrasts are descriptive."""
import os
for name in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[name]='1'
from collections import Counter
import json,argparse
from pathlib import Path
import numpy as np
from audit import audit,write_tables
from design import TASKS,METHODS,LABELS,N,save

SEED=17122026
BOOT=20000


def crossed(mat,rng,count):
    """Trial x method x scene. Multinomial multiplicities implement resampling with replacement."""
    n,m,k=mat.shape
    w=rng.multinomial(n,[1/n]*n,size=count).astype(float)
    v=rng.multinomial(k,[1/k]*k,size=count).astype(float)
    return np.stack([np.sum((w@np.ascontiguousarray(mat[:,i]))*v,axis=1)/(k*n)
                     for i in range(m)],axis=1)


def interval(point,r,alpha=.05):
    low,high=np.quantile(r,[alpha/2,1-alpha/2],method='linear')
    return dict(mean=float(point),lo=float(low),hi=float(high))


def summarize(mat,draws,group):
    values=mat.mean(axis=(0,2))
    tmeans=mat.mean(axis=2)
    rates={m:interval(values[j],draws[:,j]) for j,m in enumerate(METHODS)}
    comparisons={}
    for j,m in enumerate(METHODS[:-1]):
        d=tmeans[:,-1]-tmeans[:,j]
        delta=values[-1]-values[j]
        b=draws[:,-1]-draws[:,j]
        rec=interval(delta,b)
        if group=='macro':
            rec['family']=interval(delta,b,.05/3)
        if len(d)>1:
            leave=(d.sum()-d)/(len(d)-1)
            rec.update(leave_min=float(leave.min()),leave_max=float(leave.max()))
        rec.update(win=int((d>1e-10).sum()),tie=int((abs(d)<=1e-10).sum()),loss=int((d< -1e-10).sum()))
        comparisons[m]=rec
    return dict(rates=rates,differences=comparisons)


def intervention(x,rng,count):
    # A and H marginal effects, followed by AH - A - H + direct.
    contrast=np.array([[-.5,.5,-.5,.5],[-.5,-.5,.5,.5],[1,-1,-1,1.]])
    a=x['probe']
    p=a.mean(axis=(0,2))
    boot=crossed(a,rng,count)
    r={k:interval(v,b) for k,v,b in zip(LABELS,p,boot.T)}
    for k,v,b in zip(('A','H','AxH'),contrast@p,(boot@contrast.T).T):
        r[k]=interval(v,b)
    count_by_win=np.bincount(a.sum(axis=1).astype(int).ravel(),minlength=5)
    r['block_wins']=count_by_win.tolist()
    r['mixed']=float(count_by_win[1:4].sum()/count_by_win.sum())
    for k in ('probe_ticks','probe_limit','probe_unstarted'):
        r[k]=dict(zip(LABELS,x[k].mean(axis=(0,2)).tolist()))
    return r


def calculate(audit_result,bundles,tables,count=BOOT):
    tasks=audit_result['tasks']
    rng=np.random.default_rng(SEED)
    mats=[bundles[t]['test'] for t in tasks]
    reps=[crossed(x,rng,count) for x in mats]
    results={t:summarize(a,b,t) for t,a,b in zip(tasks,mats,reps)}
    results['macro']=summarize(np.mean(mats,axis=0),np.mean(reps,axis=0),'macro')
    diff=results['macro']['differences']
    passed=bool(diff['uniform']['mean']>=.05 and all(d['family']['lo']>0 for d in diff.values()))
    rng=np.random.default_rng(SEED+1)
    noise={}
    noise_mat=[];noise_draw=[]
    route={}
    for t in tasks:
        x=bundles[t]
        clean=x['test'][:,:,:x['noise'].shape[-1]]
        change=x['noise']-clean
        noise_mat.append(change)
        boot=crossed(change,rng,count)
        noise_draw.append(boot)
        noise[t]={m:dict(clean=float(clean[:,j].mean()),noisy=float(x['noise'][:,j].mean()),
                           **interval(change[:,j].mean(),boot[:,j])) for j,m in enumerate(METHODS)}
        route[t]=intervention(x,rng,count)
        results[t]['native']=dict(zip(METHODS,x['native'].mean(axis=(0,2)).tolist()))
        results[t]['replay']=dict(zip(METHODS,x['replay'].mean(axis=(0,2)).tolist()))
        results[t]['convergence']=dict(zip(METHODS,x['curve'].mean(axis=0).tolist()))
        results[t]['diagnostic']={}
        for m in METHODS:
            z=[a for a in tables['episodes'] if a['task']==t and a['method']==m]
            results[t]['diagnostic'][m]=dict(n=len(z),
                failures=dict(Counter(r['failure'] for r in z)),
                **{k:sum(r[k] for r in z) for k in ('touched','held','direct','at_limit','unstarted',
                                                        'vision_error','ik_flag','missing_stroke')})
    noise['macro']={m:interval(np.mean(noise_mat,axis=0)[:,j].mean(),np.mean(noise_draw,axis=0)[:,j])
                    for j,m in enumerate(METHODS)}
    return dict(seed=SEED,bootstrap=count,met_target=passed,
                quality=results,depth=noise,interventions=route)


def report(root='runs',out='tables',bank='bank',small=False,trials=None,count=BOOT):
    a,b,t=audit(root,bank,small,trials)
    summary=calculate(a,b,t,count)
    folder=Path(out)
    write_tables(folder,t)
    save(folder/'audit.json',a)
    save(folder/'results.json',summary)
    print('episodes',a['total'],'mismatch',a['mismatches'],'success changes',a['changed'])
    q=summary['quality']
    for group in [*a['tasks'],'macro']:
        print(group,*(f"{m}={x['mean']:.4f}" for m,x in q[group]['rates'].items()))
    print('Simultaneous family, percentage points')
    for m,x in q['macro']['differences'].items():
        print('Adaptive minus',m,*(round(100*x['family'][k],3) for k in ('mean','lo','hi')))
    if not small and a['trials']==N and count==BOOT:
        effect = q['macro']['differences']['uniform']['family']
        print(f"Route selection (Adaptive minus Uniform): {effect['mean']*100:+.2f} percentage points "
              f"[{effect['lo']*100:+.2f}, {effect['hi']*100:+.2f}]")
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='runs')
    p.add_argument('--bank',default='bank')
    p.add_argument('--out',default='tables')
    p.add_argument('--small',action='store_true')
    report(**vars(p.parse_args()))
