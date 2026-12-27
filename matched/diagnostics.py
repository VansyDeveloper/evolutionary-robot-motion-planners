"""Recompute prompt histories, selections, route effects and perturbation counts offline."""
from audit import get, merit
import routes as r
import sensor as v
from methods import HERE,TASKS,stamp,Program,center,replace
from collections import Counter,defaultdict
from pathlib import Path
from hashlib import sha256
import csv,itertools,json,math,random,sys
import numpy as np

def digest(obj):
    return sha256((json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n').encode()).hexdigest()

def check(row,t,s):
    assert row['seed']==s and type(row['success']) is bool
    assert 0<=row['steps']<=100 and math.isfinite(row['progress'])
    if row['success']:
        assert row['native']
        if t=='tool':assert row['held'] and row['tool_contact'] and not row['direct']

def policies(load,tot):
    lock={};selected=[];signature=stamp()
    assert len(r.ROUTES)==len(set(r.ROUTES))==24 and r.START in r.ROUTES
    for t,i in itertools.product(TASKS,range(r.R)):
        train,local,_=r.identifiers(t,i)
        base=center(t,Program('ASCPF'),True)
        rec=load(f'policy-{t}-{i}.json.gz')
        assert (rec['t'],rec['i'],rec['stamp'],rec['sha'])==(t,i,signature,r.MODEL_SHA)
        cache={}
        def observe(p,ids,rows):
            for s,x in zip(ids,rows,strict=True):
                check(x,t,s)
                assert cache.setdefault((p,s),x)==x
        assert list(rec['arms'])==list(r.SOURCES)
        for name,a in rec['arms'].items():
            assert len(a['calls'])==(0 if name=='random' else 4)
            tried=a['tried']
            obs={r.START:tried[r.START]}
            order=[]
            for j in range(4):
                options=[k for k in r.ROUTES if k not in obs]
                seed=(482017 if t=='peg' else 582017)+10*i+j
                if name=='random':
                    chosen=random.Random(seed).choice(options)
                else:
                    call=a['calls'][j]
                    prompt=r.prompt(t,name,obs)
                    grammar='root ::= '+' | '.join(json.dumps(k) for k in options)+'\n'
                    assert call['query']==dict(prompt=prompt,grammar=grammar,seed=seed,
                        n_predict=24,temperature=.65,top_p=.95,top_k=40,cache_prompt=False,stream=False)
                    chosen=call['output']
                    assert (chosen not in options)==bool(call.get('invalid'))
                    assert 0<call['n_in']<=2048 and 0<=call['n_out']<=24
                    tot.update(calls=1,prompt_tokens=call['n_in'],output_tokens=call['n_out'],
                               latency_seconds=call['elapsed'],invalid=int(chosen not in options))
                    if chosen not in options:chosen=r.START
                obs[chosen]=tried[chosen];order.append(chosen)
            assert list(obs)==list(tried)
            for k,rows in obs.items():observe(replace(base,ops=k),train,rows)
            route=max(obs,key=lambda k:merit(obs[k]))
            assert route==a['chosen']
            probes=r.tune(t,replace(base,ops=route))
            assert [p.json() for p in probes]==a['probe']
            for p,rows in zip(probes,a['local'],strict=True):observe(p,local,rows)
            best=max(range(7),key=lambda j:merit(a['local'][j]))
            assert best==a['winner']
            selected.append([t,i,name,*order,route,best])
            for j,k in enumerate((0,best)):lock[f'{t}-{i}-{name}-{j}']=a['probe'][k]
            tot.update(route_queries=40,numeric_queries=56)
        assert len(cache)==rec['real']
        tot.update(search_calls=len(cache),search_seconds=rec['seconds'])
    assert lock==load('routes-lock.json')
    assert tot['calls']==144 and tot['route_queries']==1920 and tot['numeric_queries']==2688
    return lock,selected

def trials(load,lock,tot):
    signature=digest(lock)
    rows=[];out={}
    rng=np.random.default_rng(2712096)
    for t in TASKS:
        ids=r.identifiers(t,0)[2]
        arms={(name,j):np.empty((r.R,len(ids)),dtype='i8') for name in r.SOURCES for j in [0,1]}
        for k,s in enumerate(ids):
            rec=load(f'route-{t}-{s}.json.gz')
            assert (rec['seed'],rec['t'],rec['lock'])==(s,t,signature)
            assert {k for k in lock if k.startswith(t+'-')}==set(rec['assign'])
            assert sorted(set(rec['assign'].values()))==list(range(len(rec['bank'])))
            assert len(rec['bank'])==len(rec['rows'])==len(set(Program(**p) for p in rec['bank']))
            for name,j in arms:
                for i in range(r.R):
                    key=f'{t}-{i}-{name}-{j}';idx=rec['assign'][key]
                    assert rec['bank'][idx]==lock[key]
                    x=rec['rows'][idx]
                    check(x,t,s)
                    arms[name,j][i,k]=x['success']
                    rows.append([t,i,name,j,s,int(x['success']),x['steps']])
            tot.update(test_queries=len(rec['assign']),test_calls=len(rec['bank']),test_seconds=rec['seconds'])
        p=rng.multinomial(r.R,[1/r.R]*r.R,20000)
        q=rng.multinomial(len(ids),[1/len(ids)]*len(ids),20000)
        def diff(a,b):
            d=a-b
            z=((p@d)*q).sum(axis=1)/d.size
            return dict(pp=float(100*d.mean()),interval=(100*np.quantile(z,[.025,.975])).tolist(),
                        wins=int((d>0).sum()),losses=int((d<0).sum()))
        out[t]={}
        for name in r.SOURCES:
            a,b=arms[name,0],arms[name,1]
            choices=[lock[f'{t}-{i}-{name}-0']['ops'] for i in range(r.R)]
            out[t][name]=dict(n=int(a.size),before=int(a.sum()),after=int(b.sum()),
                routes=dict(Counter(choices)),tuned=diff(b,a),vs_random_before=diff(a,arms['random',0]),
                vs_random_after=diff(b,arms['random',1]),vs_blind_before=diff(a,arms['blind',0]),
                vs_blind_after=diff(b,arms['blind',1]))
    assert tot['test_queries']==6144
    return out,rows

def sensors(load,plan,tot):
    data=defaultdict(Counter)
    sig=digest(plan)
    for t,i in itertools.product(TASKS,range(64)):
        rec=load(f'view-{t}-{i:02}.json.gz')
        seed=v.field(t,i)
        assert (rec['t'],rec['seed'],rec['lock'])==(t,seed,sig)
        order=[[name,*case] for case in v.cases(t) for name in v.selection(plan,t)]
        assert [x[:-1] for x in rec['rows']]==order
        if t=='peg':assert len({(x[-1]['half_length'],x[-1]['half_width']) for x in rec['rows']})==1
        for name,c,sd,f,x in rec['rows']:
            check(x,t,seed)
            if t=='peg':assert abs(x['measured_mm']-c)<.001
            seen=not x['vision']
            a=data[t,name,c,sd,f]
            a.update(n=1,success=int(x['success']),missing=int(not seen),seen_failed=int(seen and not x['success']),
                     missing_success=int(not seen and x['success']),native=int(x['native']),limit=int(x['steps']==100))
            tot.update(sensor_calls=1)
        tot.update(sensor_seconds=rec['seconds'])
    assert tot['sensor_calls']==4224
    columns='n success missing seen_failed missing_success native limit'.split()
    return [['task','method','clearance_mm','sd_mm','median']+columns]+[
        [a,b,c if a=='peg' else '',d,e]+[v[k] for k in columns] for (a,b,c,d,e),v in sorted(data.items())]

def calc(archive,main):
    load=get(archive);tot=Counter()
    lock,selected=policies(load,tot)
    effects,rows=trials(load,lock,tot)
    plan=get(main)('selection.json')
    assert plan['stamp']==stamp()
    sense=sensors(load,plan,tot)
    return dict(main_lock=digest(plan),routes_lock=digest(lock),total=tot,results=effects),{
      'routes':[['task','block','source','p1','p2','p3','p4','chosen','step']]+selected,
      'route_test':[['task','block','source','tuned','seed','success','ticks']]+rows,'sensing':sense}

if __name__=='__main__':
    assert __debug__
    tab,tables=calc(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'diagnostics.zip',
                    Path(sys.argv[2]) if len(sys.argv)>2 else HERE/'records.zip')
    d=Path(sys.argv[3]) if len(sys.argv)>3 else HERE/'tables'
    d.mkdir(exist_ok=True,parents=True)
    (d/'extra.json').write_text(json.dumps(tab,indent=2)+'\n',encoding='utf8')
    for k,rows in tables.items():
        with (d/(k+'.csv')).open('w',newline='',encoding='utf8') as stream:csv.writer(stream).writerows(rows)
    print(tab['total'])
    for t,a in tab['results'].items():print(t,[(n,x['before'],x['after']) for n,x in a.items()])

