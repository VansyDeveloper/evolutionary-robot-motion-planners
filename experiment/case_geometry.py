"""Reconstruct the native endpoint test for the four illustrated insertion clips.

This is a post-run explanation from evaluator records. Only the evaluator can
see the object transforms used here. The programs do not load this module.
"""
from pathlib import Path
import numpy as np
import json,csv,io

def matrix(q):
    # Unit quaternion in SAPIEN w,x,y,z order. Map a local column to world axes.
    w,x,y,z=np.asarray(q)/np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-w*x)],
                     [2*(x*z-y*w), 2*(y*z+w*x), 1-2*(x*x+y*y)]])

def coordinates(d):
    final=d['series'][-1]
    peg,box=final['peg'],final['box']
    spec=d['spec']
    tip=np.asarray(peg[:3])+matrix(peg[3:])[:,0]*spec['half'][0]
    x,y,z=matrix(box[3:]).T@(tip-np.asarray(box[:3]))-np.asarray(spec['hole'])
    r=spec['radius']
    passed=bool(x>=-.015 and abs(y)<=r and abs(z)<=r)
    assert passed==d['row']['success']==d['row']['native']
    return dict(seed=d['row']['seed'],ticks=d['row']['steps'],
               x_mm=round(1000*x,3),y_mm=round(1000*y,3),z_mm=round(1000*z,3),
               radius_mm=round(1000*r,3),success=int(passed))

if __name__=='__main__':
    rows=[]
    for pair in ('win','miss'):
        for method in ('uniform','calibrated'):
            source=Path('../film/raw')/f'peg-{pair}-{method}.json'
            if not source.exists():continue
            d=json.loads(source.read_text(encoding="utf-8"))
            rows.append(dict(method=method,commands=d['program']['ops'],**coordinates(d)))
    out=io.StringIO(newline='')
    writer=csv.DictWriter(out,fieldnames=rows[0],lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    print(out.getvalue())
    Path('tables/peg_examples.csv').write_bytes(out.getvalue().encode('utf-8'))
