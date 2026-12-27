"""Independent reconstruction of paired test effects from raw records.
No imports from the search, simulator or principal analysis. Python 3.12 + NumPy.
"""
from pathlib import Path
import os
for key in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
import csv,hashlib,json,gzip,sys,zipfile
import numpy as np
root=Path(__file__).resolve().parent
arms='uniform calibrated warm random pairs angles free guided relaxed'.split()
tasks=['peg','tool']

def score(rows):
    return (sum(k['success'] for k in rows),round(sum(k['progress'] for k in rows),5),-sum(k['steps'] for k in rows))

def audit(source,tables):
    table=json.loads((tables/'results.json').read_bytes())
    rng=np.random.default_rng(27122026)
    intervals={};rates={};expected={}
    with zipfile.ZipFile(source) as z:
        assert len(z.namelist())==len(set(z.namelist()))==459
        get=lambda k:json.loads(gzip.decompress(z.read(k+'.json.gz')))
        sha=hashlib.sha256(z.read('selection.json')).hexdigest()
        selection=json.loads(z.read('selection.json'))
        assert sha==table['audit']['selection']
        for index,t in enumerate(tasks):
            base=31000000+1000000*index
            chosen={}
            for i in range(12):
                k=f'{t}-{i:02}'
                rounds=[get(f'{k}-{g}') for g in range(8)]
                for arm in arms:
                    values=[]
                    for g,b in enumerate(rounds):
                        x=b['arms'][arm]
                        leader=max(range(8),key=lambda j:score(x['rows'][j]))
                        assert leader==x['winner']
                        assert [v['seed'] for v in x['val']]==list(range(base+i*1000+500,base+i*1000+532))
                        values.append((score(x['val']),-g,x['pop'][leader]))
                    s,ng,p=max(values)
                    chosen[f'{i:02}-{arm}']=p
                    assert selection['chosen'][k][arm]==dict(p=p,g=-ng,val=list(s))
                for arm in ['warm','calibrated','angles','pairs','random']:
                    assert rounds[1]['arms'][arm]['pop'][1]==selection['fixed'][t]
            chosen['fixed']=selection['fixed'][t]
            values={k:[] for k in chosen}
            for j in range(128):
                seed=base+100000+j
                example=get(f'test-{t}-{seed}')
                assert example['lock']==sha
                # Rebuild the mapping by program identity, ignoring the stored index.
                for k,p in chosen.items():
                    row=example['rows'][example['bank'].index(p)]
                    assert row['seed']==seed
                    values[k].append(int(row['success']))
                    i,m=(-1,'fixed') if k=='fixed' else k.split('-')
                    expected[t,int(i),m,seed]=(int(row['success']),row['steps'],row['vision'])
            X={m:np.array([values[f'{i:02}-{m}'] for i in range(12)]) for m in arms}
            X['fixed']=np.array([values['fixed']])
            rates[t]=X
            for m,y in X.items():
                assert table[t]['rates'][m]['n']==y.sum() and table[t]['rates'][m]['cells']==y.size
            W=rng.multinomial(12,[1/12]*12,20000).astype(float)
            V=rng.multinomial(128,[1/128]*128,20000).astype(float)
            intervals[t]={}
            for pair,e in table[t]['effects'].items():
                a,b=pair.split('-');d=X[a]-X[b]
                assert int(d.sum())==e['net'] and int((d==1).sum())==e['wins'] and int((d==-1).sum())==e['losses']
                # Reverse the order of matrix contractions relative to analysis.py.
                result=((V@d.T)*W).sum(axis=1)/1536
                intervals[t][pair]=result
                np.testing.assert_allclose(e['interval'],100*np.percentile(result,[2.5,97.5]),atol=1e-10,rtol=0)
    for m,v in table['mean']['rates'].items():
        assert v['n']==sum(rates[t][m].sum() for t in tasks)
        assert v['cells']==sum(rates[t][m].size for t in tasks)
    for pair,e in table['mean']['effects'].items():
        lo,hi=100*np.percentile((intervals['peg'][pair]+intervals['tool'][pair])/2,[2.5,97.5])
        np.testing.assert_allclose(e['interval'],[lo,hi],atol=1e-10,rtol=0)
        a,b=pair.split('-')
        net=sum(int((rates[t][a]-rates[t][b]).sum()) for t in tasks)
        assert e['net']==net and abs(e['pp']-100*net/3072)<1e-10
    with (tables/'test.csv').open(encoding='utf8',newline='') as f:
        assert len(expected)==27904
        for t,i,m,s,u,n,v in list(csv.reader(f))[1:]:
            assert expected.pop((t,int(i),m,int(s)))==(int(u),int(n),v)
        assert not expected
    print('Independent recount verified 216 selections, 27,904 test assignments and 27 paired intervals.')
    print('Primary estimate',table['mean']['effects']['calibrated-random']['pp'])
if __name__=='__main__':
    assert __debug__
    audit(Path(sys.argv[1]) if len(sys.argv)>1 else root/'records.zip',
          Path(sys.argv[2]) if len(sys.argv)>2 else root/'tables')

