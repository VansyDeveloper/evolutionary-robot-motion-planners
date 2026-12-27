"""Walk through the first hook block from the recorded training and test scenes."""
import gzip,json,zipfile,sys
from pathlib import Path

def walk(archive):
    def merit(row):
        return (sum(r['success'] for r in row),round(sum(r['progress'] for r in row),5),-sum(r['steps'] for r in row))
    with zipfile.ZipFile(archive) as z:
        def read(k):return json.loads(gzip.decompress(z.read(k+'.json.gz')))
        arms=read('policy-tool-0')['arms']
        t=arms['trace']
        routes={k:merit(v) for k,v in t['tried'].items()}
        probes=list(map(merit,t['local']))
        winner=max(routes,key=routes.get)
        index=max(range(7),key=probes.__getitem__)
        assert t['chosen']==winner and t['winner']==index
        base=arms['blind']['probe'][0]
        route=t['probe'][0]
        tuned=t['probe'][index]
        assert dict(base,ops=winner)==route and route['ops']==tuned['ops']
        assert base['ops']=='ASCPFW' and route['ops']=='ASCHPWFW'
        before=[];mid=[];after=[];example=None
        for seed in range(36100000,36100064):
            batch=read(f'route-tool-{seed}')
            a,b,c=(batch['rows'][batch['bank'].index(x)] for x in (base,route,tuned))
            assert a['seed']==b['seed']==c['seed']==seed
            for v,x in zip((before,mid,after),(a,b,c),strict=True):
                if x['success']:assert x['native'] and x['held'] and x['tool_contact'] and not x['direct']
                v.append(x['success'])
            if example is None and not a['success'] and b['success']:
                example={'scene':seed,'before':a,'route':b,'tuned':c}
        return dict(route_merit=routes,probe_merit=probes,base=base,route=route,tuned=tuned,
            test_counts=[sum(x) for x in [before,mid,after]],denominator=len(before),
            first_route_gain=example)
if __name__=='__main__':
    assert __debug__
    p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'diagnostics.zip'
    print(json.dumps(walk(p),indent=2))

