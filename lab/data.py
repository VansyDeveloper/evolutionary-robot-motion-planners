"""Make compact, auditable 24 x 128 trial matrices for the offline viewer."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'experiment'))
from score import Evidence,METHODS,TASKS,N,splits,write,read
from cases import select

def main():
    ev=Evidence(Path('evidence.zip'))
    locks=ev.load('locked.json')
    report=read(Path('tables/results.json'))['results']
    catalog=read(Path('../film/raw/index.json'))
    trials={}
    for t in TASKS:
        pairs=select(t,ev.load)
        trials[t]=[]
        for kind,(key,i,duo) in pairs.items():
            for m,(p,row) in duo.items():
                stem=t+'-'+kind+'-'+m
                clip=read(Path('../film/raw')/(stem+'.json'))
                meta=next(r for r in catalog if r['name']==stem)
                assert clip['row']==row and clip['program']==p and meta['trial']==i
                assert len(clip['series'])==row['steps']+1
        for i in range(N):
            name=f'{t}-{i:02}'
            result=ev.load(name+'-test.json.gz')
            batch={}
            for m in METHODS:
                rec=locks[name]['chosen'][m]
                assert rec['program']==result['programs'][m]
                rows=result['rows'][m]
                assert [z['seed'] for z in rows]==splits(t,i)['test']
                batch[m]=dict(program=rec['program'],g=rec['gen']+1,
                     y=''.join('1' if r['success'] else '0' for r in rows),
                     ticks=[r['steps'] for r in rows])
            trials[t].append(batch)
    write(Path('../lab/viewer.json'),dict(trials=trials,summary=report))
if __name__=='__main__':main()
