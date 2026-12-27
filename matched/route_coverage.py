"""Count distinctive hook proposals and where the ranking relied on secondary criteria."""
from collections import Counter
from pathlib import Path
import gzip,json,zipfile
def coverage(archive):
    out={}
    ties=all_tied=0
    with zipfile.ZipFile(archive) as z:
        for task in ['peg','tool']:
            counts={name:Counter() for name in ['random','blind','score','trace']}
            for block in range(6):
                rec=json.loads(gzip.decompress(z.read(f'policy-{task}-{block}.json.gz')))
                for name,a in rec['arms'].items():
                    first,*edits=a['tried']
                    assert first=='ASCPFW' and len(edits)==4
                    high=sum('H' in s for s in edits)
                    chosen='H' in a['chosen']
                    counts[name].update(proposals=high,blocks=int(high>0),selected=int(chosen))
                    if task=='tool':assert chosen==(high>0)
                    values=[sum(v['success'] for v in subset) for subset in a['local']]
                    ties+=values.count(max(values))>1
                    all_tied+=len(set(values))==1
            out[task]=counts
    return dict(overhead=out,ties=ties,all_tied=all_tied,n=48)
if __name__=='__main__':
    assert __debug__
    print(json.dumps(coverage(Path(__file__).resolve().parent/'diagnostics.zip'),indent=2))

