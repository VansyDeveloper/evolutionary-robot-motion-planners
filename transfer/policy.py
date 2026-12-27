"""Plug-in primitives. Inputs are calibrated depth and encoder readings."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'study'))
import numpy as np, cv2
from vision import Camera,UP,heading,rect,NotVisible
from program import Program
TOP=Camera.at([0.,0.,.72],[0.,0.,0.],[0.,1.,0.],1280,.865)

UNDER=Camera.at([-.030,0.,.0002],[-.030,0.,.105],[0.,1.,0.],1280,2.2)

def plate(depth,height,dimensions):
    z=TOP.eye[2]-depth
    mask=(abs(z-height)<.0014).astype(np.uint8)
    regions,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    best=None
    for r in regions:
        if cv2.contourArea(r)<120:continue
        x,y,w,h=cv2.boundingRect(r)
        m=np.zeros_like(mask)
        cv2.drawContours(m,[r],-1,1,-1)
        uv,a,b,yaw=rect(m)
        scale=(TOP.eye[2]-height)*TOP.scale
        err=abs(a*scale-dimensions[0])+abs(b*scale-dimensions[1])
        if best is None or err<best[0]:
            best=(err,TOP.to_world(uv,TOP.eye[2]-height),yaw)
    if best is None or best[0]>.009:raise NotVisible('plate '+str(height))
    return best[1],best[2]

def perceive(depth):
    base,theta=plate(depth,.024,(.04,.03))
    rim,psi=plate(depth,.150,(.10,.02))
    theta=(theta+np.pi/2)%np.pi-np.pi/2
    psi=psi%np.pi-np.pi/2
    base[2]=.012
    rim[2]=.10
    return base,theta,rim-.010*heading(psi),psi

def anchors(s,p):
    base,theta,face,yaw=s
    along=p.grasp*.001
    ax=heading(yaw)
    offset=.001*(p.y*np.cross(UP,ax)+p.z*UP)
    grasp=base+along*heading(theta)
    finish=face+(-.020+along+.001)*ax+offset
    gate=finish-.052*ax
    hi=.176+.001*p.lift
    return dict(S=(grasp,theta),A=(np.r_[grasp[:2],hi],theta),
            H=(np.r_[gate[:2],hi],yaw),P=(gate,yaw),F=(finish,yaw))

def execute(arm,s,p,record=None):
    targets=anchors(s,p);closed=False
    notes=[]
    for op in p.ops:
        if arm.left<=0:break
        if op=='C':
            arm.hold(True,6)
            closed=True
        elif op=='W':
            arm.hold(closed,3)
        else:
            n={'A':15,'S':16,'H':21,'P':24,'F':24}[op]+p.slow
            arm.move(*targets[op],closed,n)
        if op=='P' and p.servo:
            from align import residual
            axis=heading(s[3]);normal=np.cross(UP,axis)
            delta=residual(UNDER,arm.inspect(),s[2],normal,axis,arm.xyz())
            if delta is not None:
                corr=-float(np.clip(delta,-.002,.002))*normal
                gate,yaw=targets['P']
                arm.move(gate+corr,yaw,True,9)
                targets['F']=(targets['F'][0]+corr,yaw)
            notes.append(['servo',None if delta is None else round(delta*1000,4),arm.left])
        notes.append([op,round(arm.width()*1000,2),arm.left])
        if record:record(op)
    arm.hold(closed,min(6,arm.left))
    return notes

