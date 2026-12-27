"""Verify all supplied contact controls and pilot tables. No files written."""
import os,sys,csv,json,io,zipfile,subprocess,hashlib
from pathlib import Path
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
import analysis,diagnostics
from itertools import zip_longest
import ledger,history,recount
from methods import stamp
D=Path(__file__).resolve().parent
def same_csv(key,rows):
    with (D/'tables'/(key+'.csv')).open(encoding='utf8',newline='') as stream:
        for i,(saved,new) in enumerate(zip_longest(csv.reader(stream),rows)):
            assert saved is not None and new is not None and saved==list(map(str,new)),(key,i)
def compare(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:compare(a[k],b[k])
    elif isinstance(a,(list,tuple)):
        for x,y in zip(a,b,strict=True):compare(x,y)
    elif isinstance(a,float):assert abs(a-b)<1e-9,(a,b)
    else:assert a==b,(a,b)
def read(name):return json.loads((D/name).read_bytes())
def verify():
    assert __debug__
    main=D/'records.zip';extra=D/'diagnostics.zip'
    assert stamp()=='8a7460344309c155b4cb018771506883eb688930ac883720499ecdc0e4ec7b3b'
    for z,n in [(main,459),(extra,269)]:
        with zipfile.ZipFile(z) as archive:
            assert len(archive.namelist())==len(set(archive.namelist()))==n
            assert archive.testzip() is None
    compare(history.scan(),read('history.json'))
    print('Source signature, historical controls and archived observations verified.',flush=True)
    summary,v,t=analysis.calc(main)
    compare(summary,read('tables/results.json'))
    compare(summary['audit'],read('runtime/testcheck.json'))
    assert summary['audit']['selection']==read('runtime/traincheck.json')['selection']
    assert summary['audit']['selection'] in (D/'runtime/lock.txt').read_text()
    assert (D/'runtime/pretrain.txt').read_text().splitlines()[0]==stamp()
    for entry in (D/'runtime/extrastamp.txt').read_text().splitlines()[:4]:
        digest,name=entry.split('  ')
        assert digest==hashlib.sha256((D.parent/name).read_bytes()).hexdigest()
    assert hashlib.sha256((D/'runtime/views.npz').read_bytes()).hexdigest()==read('camera/case.json')['input_sha256']
    same_csv('validation',[['task','run','method','budget','current','best'],*v])
    same_csv('test',[['task','run','method','seed','success','ticks','vision'],*t])
    recount.audit(main,D/'tables')
    alternatives,tabs=diagnostics.calc(extra,main)
    compare(alternatives,read('tables/extra.json'))
    for k,rows in tabs.items():same_csv(k,rows)
    print('Selection, reverse-order checks, constrained prompts and depth cases verified.',flush=True)
    assert summary['audit']['selection']==alternatives['main_lock']
    assert alternatives['routes_lock']==(D/'runtime/routes-lock.txt').read_text().strip()
    from mask_example import check as check_masks
    check_masks(D/'camera')
    from route_coverage import coverage
    scope=coverage(extra)
    assert scope['ties']==36 and scope['all_tied']==18
    assert [c['blocks'] for c in scope['overhead']['tool'].values()]==[6,3,3,4]
    assert [c['proposals'] for c in scope['overhead']['tool'].values()]==[14,11,11,14]
    from example import walk
    case=walk(extra)
    assert case['test_counts']==[1,48,47]
    assert case['first_route_gain']['scene']==36100000
    observed=case['first_route_gain']['tuned']
    assert observed['native'] and not observed['success'] and observed['direct']
    assert case['route']['z']==1 and case['tuned']==dict(case['route'],z=4)
    totals=ledger.total(summary,alternatives)
    compare(totals,read('tables/ledger.json'))
    print('Metered simulator executions',totals['metered_simulator_executions'])
if __name__=='__main__':verify()

