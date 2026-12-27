"""Offline development measurement only. Ground truth is used to score the completed visual estimate."""
from policy import UNDER,heading,UP
from align import residual
from pathlib import Path
import numpy as np
from zipfile import ZipFile
from io import BytesIO
import json
D=Path(__file__).resolve().parent
def measure():
    rows=[];errors=[];agreement=0
    with ZipFile(D/'inspection.zip') as z:
        for i in range(32):
            with np.load(BytesIO(z.read(f'{i:03}.npz')),allow_pickle=False) as t:
                axis=heading(float(t['axis']))
                normal=np.cross(UP,axis)
                est=residual(UNDER,t['d'],t['face'],normal,axis,t['arm'])
                # True centre line between the two blade tips, measured in the goal frame.
                tip=t['obj'][:3]@np.array([.016,0.,0.,1.])
                actual=float(1000*(tip-t['goal'][:3,3])@t['goal'][:3,1])
                if est is not None:
                    est=1000*est
                    errors.append(abs(est-actual))
                    agreement+=int((est>=0)==(actual>=0))
                rows.append(dict(scene=41000100+i,estimate_mm=est,actual_mm=actual))
    return dict(available=len(errors),same_sign=agreement,total=len(rows),
                mae_mm=float(np.mean(errors)),largest_mm=float(max(errors)),cases=rows)
if __name__=='__main__':
    print(json.dumps(measure(),indent=2))

