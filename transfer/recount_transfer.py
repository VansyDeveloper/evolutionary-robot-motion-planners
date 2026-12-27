"""Second implementation. Verify selection from episode rows and all paired contrasts independently."""
from pathlib import Path
import json,gzip,zipfile,hashlib,csv,sys
import numpy as np
D=Path(__file__).resolve().parent
def key(p):
    return tuple(p[k] for k in ['ops','slow','grasp','servo'])
def check(folder=D):
    report=json.loads((folder/'tables/results.json').read_bytes())
    assert hashlib.sha256((folder/'observations.zip').read_bytes()).hexdigest() in (folder/'runtime.txt').read_text()
    chosen={}
    names=['cold','library','span']
    X={k:np.zeros((4,16,96),dtype=np.int64) for k in names+['off','single','fixedoff']}
    count=0
    with zipfile.ZipFile(folder/'observations.zip') as z:
        def get(name):return json.loads(gzip.decompress(z.read(name+'.json.gz')))
        for i in range(16):
            r=get(f'train-{i:02}')
            tr={(key(a),o['seed']):o for a,o in r['cases']}
            count+=len(tr)
            def cost(ops,j,n):
                ran=[tr[key(ops),42000000+100*i+s] for s in range(j,j+n)]
                return (-sum(y['success'] for y in ran),round(sum(y['distance'] for y in ran),5),sum(y['steps'] for y in ran))
            for m in names:
                history=[]
                for g,h in enumerate(r['history'][m]):
                    assert len(h['pop'])==3
                    if g:assert h['pop'][0]==train_leader
                    a=min(range(3),key=lambda n:cost(h['pop'][n],10*g,4))
                    assert h['winner']==a
                    train_leader=h['pop'][a]
                    history.append((cost(train_leader,50,8),g,train_leader))
                    program=min(history)[2]
                    chosen[f'{i:02}/{m}/{g}']=program
                    assert h['incumbent']==program
            chosen[f'{i:02}/off/3']=dict(chosen[f'{i:02}/library/3'],servo=False)
        chosen['single/on']=dict(ops='ASCAHPF',slow=0,grasp=0,servo=True)
        chosen['single/off']=dict(chosen['single/on'],servo=False)
        assert chosen==json.loads(z.read('locked.json'))['choices']
        assert count==report['counts']['train_calls']
        assert report['counts']['test_queries']==len(chosen)*96
        for j in range(96):
            r=get(f'test-{j:02}')
            assert r['seed']==43000000+j
            for a,v in chosen.items():
                row=r['rows'][r['bank'].index(v)]
                x=row['success']
                assert x==(row['distance']<=5 and row['angle']<=.2)
                if a.startswith('single/'):X['single' if v['servo'] else 'fixedoff'][-1,:,j]=x
                else:
                    i,m,g=a.split('/')
                    X[m][int(g),int(i),j]=x
    for m in names:
        assert report['curves'][m]==X[m].sum(axis=(1,2)).tolist()
    rng=np.random.default_rng(271242)
    u=rng.multinomial(16,[1/16]*16,size=20000)
    v=rng.multinomial(96,[1/96]*96,size=20000)
    def contrast(d,entry):
        samples=(v@d.T*u).sum(axis=1)*100/d.size
        low,high=np.percentile(samples,[2.5,97.5])
        assert abs(d.sum()*100/d.size-entry['pp'])<1e-9
        assert np.max(np.abs([low-entry['interval'][0],high-entry['interval'][1]]))<1e-8
    for a,b in [('library','cold'),('library','span'),('span','cold')]:
        r=report['contrasts'][a+'-'+b]
        diff=X[a]-X[b]
        for g,z in enumerate(diff):contrast(z,r[str(20*(g+1))])
        contrast(diff.sum(axis=0)/4,r['average'])
    contrast(X['library'][-1]-X['off'][-1],report['contrasts']['feedback'])
    contrast(X['single'][-1]-X['fixedoff'][-1],report['contrasts']['fixed_feedback'])
    with zipfile.ZipFile(folder/'timing.zip') as z:
        registry=list(dict.fromkeys(key(p) for k,p in chosen.items() if k.endswith('/library/3') or k=='single/on'))
        control=np.zeros((17,96),dtype='i8')
        for j in range(96):
            records=get(f'zero-{j:02}')
            for i in range(17):
                variant=chosen['single/on' if i==16 else f'{i:02}/library/3']
                obs=records[registry.index(key(variant))]
                assert obs['seed']==43000000+j
                control[i,j]=int(obs['distance']<=5 and obs['angle']<=.2)
    for prefix,A,B,C in [('',X['library'][-1],control[:-1],X['off'][-1]),('fixed_',X['single'][-1],np.tile(control[-1],(16,1)),X['fixedoff'][-1])]:
        for label,x,y in [('on_zero',A,B),('zero_off',B,C)]:
            entry=report['timing'][prefix+label]
            assert x.mean()==entry['success_a']/entry['n'] and y.mean()==entry['success_b']/entry['n']
            contrast(x-y,entry)
    prior=json.loads((folder.parent/'matched/tables/ledger.json').read_bytes())
    c=report['counts']
    assert prior['metered_simulator_executions']+249+960+count+(96+4)*report['distinct_test_programs']==report['study_total']
    print('Reconstructed 192 choices, 20160 assignments, 1632 timing controls and 21 paired intervals.')
if __name__=='__main__':
    assert __debug__
    check()

