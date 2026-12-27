"""Read-only acceptance test for the published study. Run in experiment/."""
import sys
import hashlib
import json
import zipfile
import gzip
import io
import csv
from pathlib import Path
from collections import Counter

sys.dont_write_bytecode=True
from independent import audit as independent
from score import Evidence,collect,inference,BANK,TASKS
from duplicate_audit import duplicates


def obj(name):
    return json.loads(Path(name).read_text(encoding="utf-8"))


def digest(b):
    return hashlib.sha256(b).hexdigest()


def check():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    assert Path('locked.json').exists(), 'Run in experiment/'
    data,meta,columns=collect(Evidence(Path('evidence.zip')),BANK)
    assert obj('tables/audit.json')==meta
    for name,rows in columns.items():
        s=io.StringIO(newline='')
        w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
        assert s.getvalue()==Path('tables',name+'.csv').read_text(encoding='utf-8'),name
    first=inference(data)
    original=obj('tables/results.json')
    import numpy as np
    # Compare data rather than serialization to tolerate harmless roundoff.
    def same(a,b):
        if isinstance(a,dict):
            assert set(a)==set(b)
            for k,v in a.items():
                same(v,b[k])
        elif isinstance(a,list):
            for x,y in zip(a,b,strict=True):
                same(x,y)
        elif isinstance(a,float):
            assert abs(a-b)<1e-12
        else:
            assert a==b
    same(original,first)
    second=independent(Path('evidence.zip'))
    same(obj('tables/independent.json'),second)
    assert first['success']==second['confirmed']
    for k,m in enumerate(second['arms'][:3]):
        d=first['results']['macro']['differences'][m]['adjusted']
        np.testing.assert_allclose([d['mean'],d['lo'],d['hi']],
                [second['delta'][k],*second['limits'][k]],atol=1e-12,rtol=0.)
    lock=digest(Path('locked.json').read_bytes())
    assert lock==second['sha256_selections']
    print('Selection SHA-256',lock)
    total=Counter()
    seconds=0.
    with zipfile.ZipFile('evidence.zip') as src, zipfile.ZipFile('repeat_search.zip') as copies:
        assert len(copies.namelist())==72
        assert digest(src.read('runs/locked.json'))==lock
        load=lambda name:json.loads(gzip.decompress(src.read('runs/'+name)))
        for t in TASKS:
            for i in range(24):
                item=json.loads(gzip.decompress(copies.read(f'{t}-{i:02}-audit.json.gz')))
                assert (item['lock'],item['task'],item['trial'])==(lock,t,i)
                for rec,(where,p,row) in zip(item['records'],duplicates(load,t,i),strict=True):
                    assert rec==dict(slot=where,row=row)
                    total[where[1]]+=1
                seconds+=item['wall']
    summary=obj('tables/cache_audit.json')
    assert summary['lock']==lock and not summary['field_mismatches']
    assert summary['audited_by_arm']==dict(total) and summary['seconds']==seconds
    assert sum(total.values())==summary['repeated_calls']==meta['counts']['search_hits']
    assert summary['original_calls']==second['physical_search']
    assert summary['original_calls']+summary['repeated_calls']==summary['requests']==221184
    assert summary['total_physical_excluding_pilots_and_media']==313344
    print('Search requests',summary['requests'],'  Primary replay',second['paired_replays'])
    for k,m in enumerate(second['arms'][:3]):
        lo,hi=second['limits'][k]
        print(f"Calibrated minus {m}: {100*second['delta'][k]:+.3f} pp "
            f"[{100*lo:+.3f}, {100*hi:+.3f}]")
    print('Both estimates agree. All recorded replays match.')


if __name__=='__main__':
    check()
