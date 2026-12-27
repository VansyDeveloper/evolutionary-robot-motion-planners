"""Show the first mask reaching the peg detector. All conditions reuse one archived image."""
from pathlib import Path
import sys,json
from unittest.mock import patch
from sensor import distort
from methods import HERE
import numpy as np,cv2
import vision
def masks():
    src=np.load(HERE/'runtime'/'views.npz',allow_pickle=False)
    seed=int(src['seed']);assert seed==4100001
    results={};images={}
    real=vision.rect
    for name,sd,filtered in [('clean',0,0),('noisy',2,0),('filtered',2,1)]:
        d=distort(src['dtop'],seed,0,sd,filtered)
        captured=[]
        def watch(mask,min_pixels=100):
            captured.append((mask.copy(),min_pixels))
            return real(mask,min_pixels)
        error=''
        try:
            with patch.object(vision,'rect',watch):vision.upper(src['top'],d,'peg')
        except vision.NotVisible as e:error=str(e)
        m,th=captured[0]
        cc,_=cv2.findContours(m.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        area=max([cv2.contourArea(c) for c in cc],default=0)
        results[name]=dict(scene=seed,tick=10,minimum_area=th,area_px2=area,pixels=int(m.sum()),
                            regions=len(cc),rejection=error)
        images[name]=m
    # Fix one common crop, using the outer boundary in the original image.
    yy,xx=np.where(images['clean'])
    x=(xx.min()+xx.max())//2; y=(yy.min()+yy.max())//2
    assert min(x,y)>100 and max(x,y)<540
    cropped={}
    for k,m in images.items():
        crop=m[y-48:y+48,x-100:x+100]
        assert m.sum()==crop.sum()
        cropped[k]=np.where(crop,255,0).astype(np.uint8)
    return results,cropped
def check(dest):
    results,cropped=masks()
    assert json.loads((dest/'areas.json').read_bytes())==results
    for k,m in cropped.items():
        assert np.array_equal(cv2.imread(str(dest/(k+'.png')),0),m)
    return results
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)>1:
        dest=Path(sys.argv[1])
        dest.mkdir(parents=True,exist_ok=True)
        results,cropped=masks()
        (dest/'areas.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8')
        for k,m in cropped.items():assert cv2.imwrite(str(dest/(k+'.png')),m)
    else:dest=HERE/'camera'
    print(check(dest))

