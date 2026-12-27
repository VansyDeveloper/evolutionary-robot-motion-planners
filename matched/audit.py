"""Independent accounting and full replay of decisions from the saved observations."""
from methods import *
import gzip,zipfile,json,math
from collections import defaultdict,Counter

def get(folder):
    folder=Path(folder)
    if folder.is_dir():return lambda p:read(folder/p)
    z=zipfile.ZipFile(folder)
    def load(p):
        raw=z.read(p)
        return json.loads(gzip.decompress(raw) if p.endswith('.gz') else raw)
    return load

def merit(row):
    return (sum(x['success'] for x in row),round(sum(x['progress'] for x in row),5),-sum(x['steps'] for x in row))

def replay(t,i,load,token):
    key=f'{t}-{i:02}'
    cache={}
    results={}
    a,b=seeds(t,i)
    lines={m:start(t,i) for m in NAMES}
    total=0
    seconds=0
    for g in range(8):
        rec=load(f'{key}-{g}.json.gz')
        assert (rec['t'],rec['i'],rec['g'],rec['stamp'])==(t,i,g,token)
        assert list(rec['arms'])==list(NAMES)
        seconds+=rec['seconds']
        size=len(cache)
        def check(p,obs,ids):
            assert [x['seed'] for x in obs]==ids
            for x in obs:
                assert cache.setdefault((p,x['seed']),x)==x
                assert type(x['success'])==bool and math.isfinite(x['progress']) and 0<=x['steps']<=100
                if t=='tool' and x['success']:assert x['native'] and x['held'] and x['tool_contact'] and not x['direct']
        for m,block in rec['arms'].items():
            ps,tags=lines[m]
            assert block['pop']==[p.json() for p in ps] and block['parents']==tags
            assert len(ps)==len(tags)==len(block['rows'])==8
            for p,obs in zip(ps,block['rows']):check(p,obs,a[g])
            j=max(range(8),key=lambda j:merit(block['rows'][j]))
            assert j==block['winner']
            check(ps[j],block['val'],b)
            value=merit(block['val'])
            if m not in results or tuple(results[m]['val'])<value:
                results[m]=dict(p=ps[j].json(),g=g,val=list(value))
            if g<7:lines[m]=advance(m,t,i,g,ps,block['rows'])
        if g==1:
            f=center(t,Program('ASCPF'),True)
            assert rec['fixed']==f.json()
            for m in ('warm','random','angles','pairs','calibrated'):
                assert rec['arms'][m]['pop'][1]==rec['fixed']
            check(f,rec['fixedval'],b)
        assert rec['calls']==len(cache)-size
        total+=rec['calls']
    return results,total,seconds

def verify(folder,train_only=False):
    load=get(folder)
    token=stamp()
    lock=load('selection.json')
    assert lock['stamp']==token
    digest=hashlib.sha256((json.dumps(lock,ensure_ascii=False,separators=(',',':'))+'\n').encode()).hexdigest()
    counts=Counter()
    for t in TASKS:
        lookup={'fixed':lock['fixed'][t]}
        assert lookup['fixed']==center(t,Program('ASCPF'),True).json()
        for i in range(N):
            key=f'{t}-{i:02}'
            result,calls,seconds=replay(t,i,load,token)
            assert result==lock['chosen'][key]
            counts['train_calls']+=calls;counts['train_seconds']+=seconds
            counts['search_queries']+=8*96*len(NAMES)
            counts['fixedval_queries']+=32
            for m in NAMES:lookup[f'{i:02}-{m}']=result[m]['p']
        if train_only:continue
        for k,s in enumerate(test_seeds(t)):
            def test(stage):
                rec=load(f'{stage}-{t}-{s}.json.gz')
                assert rec['stamp']==token and rec['lock']==digest and rec['seed']==s and rec['t']==t
                assert set(lookup)==set(rec['assign'])
                assert len(rec['bank'])==len(rec['rows'])==len(set(Program(**p) for p in lookup.values()))
                assert set(rec['assign'].values())==set(range(len(rec['bank'])))
                for name,j in rec['assign'].items():assert rec['bank'][j]==lookup[name]
                assert all(r['seed']==s for r in rec['rows'])
                if t=='tool':
                    assert all(not x['success'] or (x['held'] and x['native'] and x['tool_contact'] and not x['direct']) for x in rec['rows'])
                counts[stage+'_calls']+=len(rec['rows'])
                counts[stage+'_seconds']+=rec['seconds']
                counts[stage+'_queries']+=len(lookup)
                return {name:rec['rows'][j] for name,j in rec['assign'].items()}
            full=test('test')
            if k in (0,31,62,93,124):assert full==test('reverse'),(t,s)
    assert counts['search_queries']==165888
    if not train_only:assert counts['test_queries']==27904
    return dict(signature=token,selection=digest,counts=counts)

if __name__=='__main__':
    assert __debug__
    print(json.dumps(verify(sys.argv[1] if len(sys.argv)>1 else HERE/'records.zip','--train-only' in sys.argv),indent=2))

