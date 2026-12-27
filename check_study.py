"""Recompute the cross-stage statements. Python 3.10+, standard library only."""
from pathlib import Path
from collections import Counter
import csv, gzip, json, zipfile
root=Path(__file__).resolve().parent
def data(p):return json.loads((root/p).read_bytes())
def rows(p):
    with (root/p).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def check(x,y):
    if x!=y:raise ValueError(f'{x} vs expected {y}')
    return x
early=sum(int(x['simulation_episodes'] or 0) for x in rows('evidence/costs.csv'))
check(early,37440)
for folder,expected in [('feedback',[10,10]),('choices',[12,13])]:
    items=sorted((root/'evidence'/folder).glob('*.check.json'))
    check(len(items),10)
    total=Counter()
    for f in items:
        rec=data(f); edit=data(f.with_name(f.name.replace('.check.','.edit.')))
        if folder=='feedback':
            check(data(f.with_name(f.name.replace('.check.','.input.')))['parent'],edit['child'])
        check([x['seed'] for x in rec['child']],[x['seed'] for x in rec['parent']])
        for group in ['parent','child']:
            check(len(rec[group]),8)
            total[group]+=sum(x['success'] for x in rec[group])
    print(folder,check([total['parent'],total['child']],expected),'of 80')
counts=Counter(); wins=Counter()
for e in rows('evidence/route_episodes.csv'):
    counts[e['method']]+=1; wins[e['method']]+=int(e['strict'])
noise=rows('evidence/route_noise_diagnostics.csv')
check(sum(int(x['missing_silhouette']) for x in noise if x['task']=='peg'),6144)
for m,expected in [('uniform',75.89),('adaptive',73.33)]:
    print('route',m,check(round(wins[m]*100/check(counts[m],9216),2),expected))
d=Counter()
for x in rows('evidence/route_interventions.csv'):d[x['task'],x['route']]+=int(x['strict'])
for t,expected in [('peg',[36.07,29.10,42.32,27.99]),('tool',[.52,5.08,40.36,74.35]),('poke',[99.74]*4)]:
    print(t,check([round(100*d[t,r]/1536,2) for r in ['direct','lift','transfer','both']],expected))
route=check(sum(data('evidence/route_audit.json')['counts'].values()),331776)
for t,v in [('peg',[417,512,768]),('tool',[969,1106,1152])]:
    g=data('experiment/tables/development.json')[t]
    check([g[k] for k in ['baseline','edited','pairs']],v)
a=data('experiment/tables/audit.json')['counts']
c=data('experiment/tables/cache_audit.json')
check(a['physical_search']+a['search_hits'],a['charged'])
check(a['search_hits'],c['repeated_calls'])
last=check(a['physical_study']+c['repeated_calls']+a['dev'],330240)
print('Executions through the three-task comparison, including replays:',check(early+route+last,699456))
out=Counter(); first=final=0
with zipfile.ZipFile(root/'experiment/evidence.zip') as z:
    def read(k):return json.loads(gzip.decompress(z.read('runs/'+k+'.json.gz')))
    for task in ['peg','tool','poke']:
        y=Counter()
        for i in range(24):
            key=f'{task}-{i:02}'
            p=read(key+'-g0')['methods']['calibrated']['pop']
            g=read(key+'-g1')['methods']['calibrated']
            check(g['parents'][0][1],'elite')
            first+=g['winner']==0
            test=read(key+'-test')
            final+=test['programs']['calibrated'] in p
            for m,r in test['rows'].items():
                check([e['seed'] for e in r],[e['seed'] for e in test['rows']['uniform']])
                check(len(r),128)
                y[m]+=sum(e['success'] for e in r)
        out.update(y)
        print(task,dict(y))
check([first,final],[0,0])
check([out[m] for m in ['uniform','fixed','calibrated']],[6976,7968,8155])
print('Per method 9216. Net gains:',out['fixed']-out['uniform'],out['calibrated']-out['fixed'])
ledger=data('matched/tables/ledger.json')
check(ledger['historical_subtotal'],early+route+last)
check(ledger['experimental_subtotal'],sum(ledger['experiments'].values()))
cost=early+route+last+ledger['runtime_checks']+ledger['experimental_subtotal']
print('Executions through the depth study:',check(cost,ledger['metered_simulator_executions']))


plug=data('transfer/tables/results.json')
print('Executions including connector trials:',check(cost+plug['counts']['physical_total'],plug['study_total']))
print('OK')
