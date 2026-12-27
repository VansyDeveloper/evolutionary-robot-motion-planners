"""A trace of the perception algorithm for the example insertion, independent of selection.
The capture command needs the simulator. The figure command needs NumPy and OpenCV.
"""
import sys,os,json,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'study'))
import numpy as np
import cv2
from vision import SIDE,TOP,opening,upper
import unittest.mock as mock
SEED=4100001
def capture(dest):
    from world import World
    w=World('peg')
    try:
        w.reset(SEED)
        a,b=w.images()
        assert w.ticks==10
        np.savez_compressed(dest,seed=SEED,top=a[0],dtop=a[1],side=b[0],dside=b[1])
    finally:w.close()

def inspect(source,dest):
    dest.mkdir(exist_ok=True,parents=True)
    data=np.load(source,allow_pickle=False)
    assert int(data['seed'])==SEED
    obj,box=upper(data['top'],data['dtop'],'peg')
    target,theta=opening(box,data['dside'])
    seen=[];original=cv2.findContours
    def trace(a,*args):
        contours,h=original(a,*args)
        seen.append((a.copy(),contours,h))
        return contours,h
    with mock.patch.object(cv2,'findContours',trace):
        pt,th=opening(box,data['dside'])
    assert np.array_equal(pt,target) and th==theta and len(seen)==1
    mask,contours,h=seen[0]
    hole=max([c for c,r in zip(contours,h[0]) if r[3]>=0 and cv2.contourArea(c)>135],key=cv2.contourArea)
    x,y,w,h=cv2.boundingRect(hole)
    def project(c,p):
        a=(p-c.eye)@c.axes
        return np.rint(a[:2]/(a[2]*c.scale)+c.size/2-.5).astype(int)
    centre=project(SIDE,target)
    assert x<=centre[0]<=x+w and y<=centre[1]<=y+h
    for key in ('top','side'):
        raw=data[key];assert raw.shape==(640,640,3)
        bgr=cv2.cvtColor(raw,cv2.COLOR_RGB2BGR)
        if key=='side':
            cv2.drawContours(bgr,[hole],-1,(120,245,70),2,cv2.LINE_AA)
            cv2.drawMarker(bgr,tuple(centre),(255,237,0),cv2.MARKER_CROSS,11,2)
        cv2.imwrite(str(dest/(key+'.png')),bgr)
    cv2.imwrite(str(dest/'mask.png'),mask*255)
    info={'seed':SEED,'tick':10,'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
        'projected_pixel_xy':centre.tolist(),'centre_estimate_m':target.tolist(),
        'contour_area_px2':cv2.contourArea(hole),'enclosing_rectangle_xywh':[x,y,w,h]}
    (dest/'case.json').write_text(json.dumps(info,indent=2)+'\n')
    print(info)
if __name__=='__main__':
    if sys.argv[1]=='capture':capture(Path(sys.argv[2]))
    elif sys.argv[1]=='inspect':inspect(Path(sys.argv[2]),Path(sys.argv[3]))
    else:raise SystemExit('capture FILE.npz or inspect FILE.npz DIRECTORY')

