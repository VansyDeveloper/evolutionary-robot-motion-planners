"""Audit only. Physically re-execute each request satisfied by the search cache.

This post-selection check is separate from the primary analysis and cannot write
to the search, selection, or test data. Worker command is documented in QA.md.
"""
import json,gzip,sys,time,zipfile,hashlib
from pathlib import Path
from collections import Counter
from experiment import TASKS,METHODS,N,Program,read,save,normalized


def duplicates(load,t,i):
    seen=set()
    for g in range(8):
        item=load(f'{t}-{i:02}-g{g}.json.gz')
        count=len(seen)
        for m in METHODS:
            a=item['methods'][m]
            for k,rows in enumerate([*a['rows'],a['val']]):
                p=Program(**a['pop'][a['winner'] if k==8 else k])
                for j,row in enumerate(rows):
                    key=(p,row['seed'])
                    if key in seen:yield [g,m,k,j],p,row
                    seen.add(key)
        assert len(seen)-count==item['physical']


def worker(k,n,out):
    from world import World
    src=Path('runs')
    lock=hashlib.sha256((src/'locked.json').read_bytes()).hexdigest()
    for j in range(3):
        t=TASKS[(j+k)%3]
        w=World(t)
        try:
            for i in range(k,N,n):
                f=out/f'{t}-{i:02}-audit.json.gz'
                if f.exists():
                    assert read(f)['lock']==lock
                    continue
                start=time.monotonic()
                saved=[]
                for where,p,ref in duplicates(lambda name:read(src/name),t,i):
                    result=normalized(w.episode(p,ref['seed']))
                    saved.append(dict(slot=where,row=result))
                save(f,dict(lock=lock,task=t,trial=i,records=saved,wall=time.monotonic()-start))
                print(t,i,len(saved),round(time.monotonic()-start),flush=True)
        finally:w.close()


def package():
    fs=sorted(Path('repeat_search').glob('*-audit.json.gz'))
    assert len(fs)==72
    with zipfile.ZipFile('repeat_search.zip','x') as out:
        for f in fs:
            info=zipfile.ZipInfo(f.name,(2026,12,17,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            out.writestr(info,f.read_bytes())


def check():
    total=Counter()
    errors=[]
    seconds=0.
    with zipfile.ZipFile('evidence.zip') as src,zipfile.ZipFile('repeat_search.zip') as dst:
        assert len(dst.namelist())==72 and dst.testzip() is None
        load=lambda name:json.loads(gzip.decompress(src.read('runs/'+name)))
        lock=hashlib.sha256(src.read('runs/locked.json')).hexdigest()
        for t in TASKS:
            for i in range(N):
                data=json.loads(gzip.decompress(dst.read(f'{t}-{i:02}-audit.json.gz')))
                assert data['lock']==lock and data['task']==t and data['trial']==i
                seconds+=data['wall']
                for entry,(where,p,row) in zip(data['records'],duplicates(load,t,i),strict=True):
                    assert entry['slot']==where
                    total[where[1]]+=1
                    if entry['row']!=row:
                        errors.append([t,i,where,sorted(k for k in row if row[k]!=entry['row'].get(k))])
    counts=read('tables/audit.json')['counts']
    hits=sum(total.values())
    assert hits==counts['search_hits'] and hits+counts['physical_search']==221184
    result=dict(lock=lock,requests=221184,original_calls=counts['physical_search'],
          audited_by_arm=dict(total),repeated_calls=hits,seconds=seconds,field_mismatches=errors,
          total_physical_excluding_pilots_and_media=counts['physical_study']+hits)
    print(json.dumps({**result,'field_mismatches':len(errors)}))
    save('tables/cache_audit.json',result)
    assert not errors


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if sys.argv[1]=='verify':check()
    elif sys.argv[1]=='pack':package()
    elif sys.argv[1]=='copies':worker(int(sys.argv[2]),int(sys.argv[3]),Path(sys.argv[4]))
    else:raise ValueError(sys.argv[1])
