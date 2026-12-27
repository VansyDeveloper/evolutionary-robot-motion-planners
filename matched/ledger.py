"""Count archived simulation executions, as distinct from assignments and independent scenes."""
from pathlib import Path
from collections import Counter
import json,gzip,zipfile,csv
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def read(p):return json.loads((ROOT/p).read_bytes())
def compatibility():
    changes=Counter()
    with zipfile.ZipFile(ROOT/'experiment/evidence.zip') as z:
        for t in ('peg','tool'):
            batch=json.loads(gzip.decompress(z.read(f'runs/{t}-00-test.json.gz')))
            source=read('matched/'+t+'.json')
            expected=[[batch['programs'][k],x] for k in ['uniform','calibrated'] for x in batch['rows'][k][:12]]
            assert source==expected
            a,b,c=[read(f'matched/runtime/{t}-{i}.json') for i in range(1,4)]
            assert len(a)==24 and a==b==c
            for (_,old),x in zip(source,a,strict=True):
                assert set(old)==set(x)
                for key in old:
                    if old[key]!=x[key]:changes[key]+=1
    assert changes==Counter(progress=12,notes=1),changes
    return dict(cross_machine_episodes=48,field_differences=dict(changes),same_machine_repeats=96)

def historical():
    counts={}
    with (ROOT/'evidence/costs.csv').open(encoding='utf8') as f:
        for r in csv.DictReader(f):
            if r['simulation_episodes']:counts[r['stage']]=int(r['simulation_episodes'])
    route=read('evidence/route_audit.json')
    counts.update({'transport_'+k:n for k,n in route['counts'].items()})
    assert sum(route['counts'].values())==route['total']
    main=read('experiment/tables/audit.json')['counts']
    for k in ['dev','physical_search','test','diagnostics','repeat']:counts['contact_'+k]=main[k]
    counts['contact_cache_audit']=read('experiment/tables/cache_audit.json')['repeated_calls']
    assert main['charged']==counts['contact_cache_audit']+main['physical_search']
    assert sum(counts.values())==699456
    return counts

def total(primary,aux):
    past=historical()
    checks=compatibility()
    rows=primary['audit']['counts']
    ext=aux['total']
    executions={'matched_'+k:rows[k+'_calls'] for k in ('train','test','reverse')}
    executions.update({'route_pilot_'+k:ext[k+'_calls'] for k in ('search','test')})
    executions['sensing_and_geometry']=ext['sensor_calls']
    assert rows['train_calls']<=rows['search_queries']+rows['fixedval_queries']
    assert rows['test_calls']<=rows['test_queries'] and rows['reverse_calls']<=rows['reverse_queries']
    assert ext['search_calls']<=ext['route_queries']+ext['numeric_queries'] and ext['test_calls']<=ext['test_queries']
    pilot=checks['cross_machine_episodes']+checks['same_machine_repeats']
    return dict(historical=past,historical_subtotal=sum(past.values()),compatibility=checks,
        runtime_checks=pilot,experiments=executions,experimental_subtotal=sum(executions.values()),
        metered_simulator_executions=sum(past.values())+pilot+sum(executions.values()))
if __name__=='__main__':
    import sys
    print(json.dumps(dict(compatibility=compatibility(),historical=historical()) if '--history' in sys.argv else
                 total(read('matched/tables/results.json'),read('matched/tables/extra.json')),indent=2))

