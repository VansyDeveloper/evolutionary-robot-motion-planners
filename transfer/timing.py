"""Follow-up after the primary results. Evaluate all final Library programs and the fixed route.
Set a valid visual correction to zero and retain the nine-tick motion. A missing observation
still skips adjustment. Pair the same 96 scenes with the frozen programs, with no selection.
"""
import sys
from pathlib import Path
from series import read,sha,save,signature,Skill
import align
original=align.residual
def neutral(*a):
    measured=original(*a)
    return None if measured is None else 0.0
def bank(choices):
    return list(dict.fromkeys(Skill(**p) for k,p in choices.items() if k.endswith('/library/3') or k=='single/on'))
def worker(root,out,i,n):
    from sim import Plug
    assert signature()=='b7a5ce7f34a569ca56ecda47758d8da6a91bca309541f47faeadbfaad180125a'
    assert sha((root/'locked.json').read_bytes())=='15a0bef91fd51a28a9675387f3e5c1f13a38d0ea414a2963ff654f3a6d6e5f13'
    ps=bank(read(root/'locked.json')['choices'])
    assert len(ps)==10
    align.residual=neutral
    env=Plug()
    try:
        for j in range(i,96,n):
            obs=[env.trial(p.program(),43000000+j) for p in ps]
            save(out/f'zero-{j:02}.json.gz',obs)
            print(i,j,len(ps),flush=True)
    finally:env.close()
if __name__=='__main__':
    worker(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]))
