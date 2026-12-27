"""Create concise, linked search histories. No metrics sampled or synthesized."""
import json,gzip,zipfile,statistics,csv,hashlib
from pathlib import Path
base=Path(__file__).resolve().parents[1]
src=base/'experiment'
read=lambda p: json.loads(p.read_bytes())
lock=read(src/'locked.json')
book={}
with zipfile.ZipFile(src/'evidence.zip') as archive:
    def get(f):return json.loads(gzip.decompress(archive.read('runs/'+f+'.json.gz')))
    for t in ('peg','tool','poke'):
        batch=[]
        for i in range(24):
            k=f'{t}-{i:02}'; winner=lock[k]['chosen']['calibrated']
            trace=[]
            for g in range(8):
                r=get(f'{k}-g{g}')['methods']['calibrated']
                pop=[dict(**p,train=sum(int(x['success']) for x in rows),origin=link)
                     for p,rows,link in zip(r['pop'],r['rows'],r['parents'],strict=True)]
                assert len(pop)==8
                trace.append(dict(pop=pop,winner=r['winner'],score=sum(int(x['success']) for x in r['val'])))
            w=trace[winner['gen']]
            assert all(w['pop'][w['winner']][key]==v for key,v in winner['program'].items())
            test=get(k+'-test')['rows']['calibrated']
            batch.append(dict(history=trace,selected=winner['gen'],passed=sum(int(r['success']) for r in test)))
        book[t]=batch
        index=read(base/'film/raw/index.json')
        test0=next(x for x in index if x['name']==t+'-win-calibrated')
        clip=read(base/f'film/raw/{t}-win-calibrated.json')
        assert clip['program']==lock[f"{t}-{test0['trial']:02}"]['chosen']['calibrated']['program']
        print(t,test0['trial'],clip['row']['seed'],clip['events'],batch[test0['trial']]['passed'])
print('hook',[(z['pop'][z['winner']]['ops'],z['score']) for z in book['tool'][0]['history']])
print('candidates',book['tool'][0]['history'][0]['pop'])
with open(src/'tables/curves.csv',newline='') as f: rows=list(csv.DictReader(f))
book['curves']={m:[round(statistics.mean(100*float(r['best']) for r in rows if r['method']==m and int(r['generation'])==g),4) for g in range(1,9)] for m in ['uniform','paired','guided','calibrated']}
print(book['curves'])
(base/'lab/history.json').write_text(json.dumps(book,separators=(',',':'))+'\n',encoding='utf-8',newline='\n')
