"""Positions from recorded simulator transforms in metres, quaternions in wxyz."""
from pathlib import Path
import json,numpy as np
BASE=Path(__file__).resolve().parent
def transform(r):
    x,y,z,w,i,j,k=r
    u=np.array([i,j,k]);S=np.array([[0,-k,j],[k,0,-i],[-j,i,0]])
    R=np.eye(3)+2*(w*S+S@S)/(w*w+u@u)
    return np.array([x,y,z]),R
def terminal(arm,case='win'):
    p=BASE/'raw'/f'peg-{case}-{arm}.json'
    doc=json.loads(p.read_bytes())
    pose=doc['series'][-1]
    b,B=transform(pose['box'])
    peg,P=transform(pose['peg'])
    tip=peg+P[:,0]*doc['spec']['half'][0]
    local=B.T@(tip-b)-doc['spec']['hole']
    row=doc['row']
    assert bool(local[0]>=-.015 and max(abs(local[1:]))<=doc['spec']['radius'])==row['success']
    return dict(method=arm,seed=row['seed'],ticks=row['steps'],success=row['success'],
                ops=doc['program']['ops'],local_mm=(local*1000).round(3).tolist())
def mouth_error():
    """Compare the re-captured image estimate to an archived static fixture after inference."""
    doc=json.loads((BASE/'raw/peg-win-calibrated.json').read_bytes())
    camera=json.loads((BASE.parent/'matched/camera/case.json').read_bytes())
    assert doc['row']['seed']==camera['seed']==4100001
    b,R=transform(doc['series'][camera['tick']]['box'])
    reference=np.array(doc['spec']['hole'])
    reference[0]=-doc['spec']['half'][0]
    return 1000*(R.T@(camera['centre_estimate_m']-b)-reference)
if __name__=='__main__':
    print('Example socket front residual in mm',mouth_error().round(3))
    for case in ('win','miss'):
        for arm in ('uniform','calibrated'):print(terminal(arm,case))

