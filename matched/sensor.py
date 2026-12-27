"""Perturb only the depth channel or the physical socket. Never change actions on test data."""
from methods import *
import numpy as np
import cv2, time, os
LEVELS=(0,1,2,3,5)
def cases(t):
    plan=[(3,sd,filtering) for sd in LEVELS for filtering in (0,1)]
    if t=='peg':plan.extend([(1,0,0),(5,0,0)])
    return plan
def selection(plan,t):
    b=plan['chosen'][t+'-00']
    return {'fixed':plan['fixed'][t],'uniform':b['uniform']['p'],'calibrated':b['calibrated']['p']}
def field(t,k):return (33000000 if t=='peg' else 34000000)+k
def distort(d,seed,idx,sd,filtered):
    valid=d>0
    if sd:
        rng=np.random.default_rng([seed,idx,27423])
        d=np.where(valid,d+np.float32(sd/1000)*rng.standard_normal(d.shape,dtype=np.float32),d)
    if filtered:
        # Preserve unobserved pixels. Restore the millimetre depth lattice.
        d=np.where(valid,np.rint(cv2.medianBlur(d,5)*1000)*np.float32(.001),d)
    return d
def run(i,n,folder):
    from world import World
    import logging
    logging.getLogger("mani_skill").setLevel(logging.ERROR)
    class SensorWorld(World):
        def sense(self,cam,idx):
            rgb,d=super().sense(cam,idx)
            return rgb,distort(d,self.seed,idx,self.sd,self.filtered)
    lock=folder/'selection.json'
    sha=hashlib.sha256(lock.read_bytes()).hexdigest()
    assert sha==os.environ['MIPT_LOCK']
    plan=read(lock)
    assert plan['stamp']==stamp()
    for t in TASKS:
        policies=selection(plan,t)
        w=SensorWorld(t)
        try:
            if t=='peg':assert w.env._clearance==.003
            for k in range(i,64,n):
                seed=field(t,k)
                file=folder/f'view-{t}-{k:02}.json.gz'
                if file.exists():
                    assert read(file)['lock']==sha
                    continue
                tic=time.monotonic();rows=[]
                for clearance,w.sd,w.filtered in cases(t):
                    if t=='peg':w.env._clearance=clearance/1000
                    for name,p in policies.items():
                        r=normalized(w.episode(Program(**p),seed))
                        if t=='peg':
                            # Export evaluation-only dimensional checks after execution.
                            half=w.env.peg_half_sizes[0]
                            actual=float(w.env.box_hole_radii[0])-float(half[1])
                            assert abs(actual*1000-clearance)<1e-3
                            r['measured_mm']=round(actual*1000,3)
                            r['half_length']=round(float(half[0]),6)
                            r['half_width']=round(float(half[1]),6)
                        rows.append([name,clearance,w.sd,w.filtered,r])
                save(file,dict(lock=sha,seed=seed,t=t,rows=rows,seconds=time.monotonic()-tic))
                print(t,k,len(rows),round(time.monotonic()-tic,2),flush=True)
        finally:w.close()
if __name__=='__main__':run(int(sys.argv[1]),int(sys.argv[2]),Path(sys.argv[3]))

