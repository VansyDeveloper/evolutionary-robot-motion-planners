"""Perception. Input: registered color and metric optical depth, in a calibrated cell.
There is no dependency here on the simulator or its object IDs.
"""
from dataclasses import dataclass
import cv2
import numpy as np

cv2.setNumThreads(1)
UP = np.array([0., 0., 1.])


class NotVisible(ValueError):
    pass


@dataclass
class Camera:
    eye: np.ndarray
    axes: np.ndarray
    size: int
    fov: float

    @classmethod
    def at(cls, eye, target, up, size, fov):
        forward = np.subtract(target, eye)
        forward /= np.linalg.norm(forward)
        right = np.cross(forward, up)
        right /= np.linalg.norm(right)
        down = np.cross(forward, right)
        return cls(np.array(eye), np.column_stack((right,down,forward)), size, fov)

    @property
    def scale(self):
        return 2*np.tan(self.fov/2)/self.size

    def ray(self, uv):
        xy = (np.array(uv) + .5 - self.size/2)*self.scale
        return self.axes[:,2]+xy@self.axes[:,:2].T

    def to_world(self, uv, depth):
        return self.eye + self.ray(uv)*np.asarray(depth)[...,None]


TOP = Camera.at([0.,.04,.93], [0.,.04,0.], [0.,1.,0.], 640,1.18)
SIDE = Camera.at([0.,-.56,.195],[0.,.25,.1],[0.,0.,1.],640,.86)


@dataclass
class Object:
    pos: np.ndarray
    yaw: float
    length: float     # half length in meters
    radius: float


def rect(mask, min_pixels=100):
    regions,_ = cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    if not regions or max(map(cv2.contourArea,regions)) < min_pixels:
        raise NotVisible("missing silhouette")
    contour = max(regions,key=cv2.contourArea)
    center,wh,angle = cv2.minAreaRect(contour)
    # top view is aligned with the table but rows run towards negative y
    theta = -np.deg2rad(angle + (90 if wh[0]<wh[1] else 0))
    return np.array(center), max(wh)+1, min(wh)+1, theta


def heading(t):
    return np.array([np.cos(t),np.sin(t),0.])


def upper(color, depth, task):
    r,g,b = [c.astype(np.int16) for c in cv2.split(color)]
    z = TOP.eye[2]-depth
    row,col = np.ogrid[:TOP.size,:TOP.size]
    low = (z>.025)&(z<.055)&(np.abs(col-320)<225)&(row>178)&(row<565)

    def shape(mask, square=True):
        uv,w,h,ang = rect(mask)
        distance = float(np.median(depth[mask]))
        p = TOP.to_world(uv,distance)
        p[2] *= .5
        if square:
            ang = (ang+np.pi/4)%(np.pi/2)-np.pi/4
        return Object(p,ang,w*distance*TOP.scale/2,h*distance*TOP.scale/2)

    if task=="poke":
        rod=shape((b>r+22)&(b>g+18)&(z>.038)&(z<.058),False)
        rod.yaw=(rod.yaw+np.pi/2)%np.pi-np.pi/2
        cube=shape((r>g+35)&(r>b+25)&(z>.031)&(z<.049))
        target=(r>g+60)&(r>b+50)&(b>=g)&(g>20)&(abs(z)<.010)&(col>370)
        uv,_,_,_=rect(target,min_pixels=40)
        mark=Object(TOP.to_world(uv,.929),0.,.05,.05)
        return rod,cube,mark
    if task == "tool":
        # A metallic surface can be almost black. The visible planar handle
        # and its L-shaped outline distinguish it from the shorter block.
        handle=(np.abs(z-.050)<.0025)&low&(col<420)
        uv,w,h,ang=rect(handle)
        p=TOP.to_world(uv,float(np.median(depth[handle])))
        p[2]=.025
        # Calibrated dimensions: bounding box 200 x 125 mm. Grasp near the heel.
        p += [-.070,-.0375,0.]
        cube=shape((np.abs(z-.042)<.006)&(b>r+15)&low)
        return Object(p,0.,.100,.025),cube
    if task=="peg":
        work=low&(row>288)&(col>188)&(col<452)
        def plane(mask):
            if not mask.any():
                raise NotVisible("no planar pixels")
            h=np.bincount(np.rint(z[mask]*1000).astype(int)).argmax()
            return mask&(np.abs(z-h/1000)<.0008)
        work=plane(work)
        peg=shape(work,False)
        orange=work&(r>g+18)&(r>b+24)
        v,u=np.nonzero(orange)
        if len(u)<30:
            raise NotVisible("no orange end")
        head=TOP.to_world([np.median(u),np.median(v)],np.median(depth[orange]))
        if (head-peg.pos)@heading(peg.yaw)<0:
            peg.yaw += np.pi
        peg.yaw=(peg.yaw+np.pi)%(2*np.pi)-np.pi
        return peg,shape(plane((z>.161)&(z<.258)&(row<313)&(np.abs(col-320)<160)))
    masks=[(r>g+25)&(r>b+25),(g>r+25)&(g>b+25),(b>g+25)&(b>r+25)]
    return tuple(shape(low&m) for m in masks[:2 if task=="stack" else 3])


def read_residual(task, obs, image):
    """Signed errors in the gate frame. Return None if the part is occluded."""
    rgb,depth=image
    part,goal,yaw=obs
    normal=np.cross(UP,heading(yaw))
    r,g,b=[v.astype(np.int16) for v in cv2.split(rgb)]
    z=TOP.eye[2]-depth
    if task=="peg":
        v,u=np.nonzero((r>g+38)&(g>b+6)&(g<165)&(z>.03)&(z<.22))
        pts=TOP.to_world(np.column_stack((u,v)),depth[v,u])-goal
        x=pts@heading(yaw)
        y=pts@normal
        valid=(x>-.059)&(x<-.001)&(abs(y)<.037)&(abs(pts[:,2]-part.pos[2])<.034)
        if valid.sum()<90:
            return None
        # The top face of the orange half is a radius above its centreline.
        lateral=(np.percentile(y[valid],2)+np.percentile(y[valid],98))/2
        height=np.median(pts[valid,2])-part.pos[2]
        return -np.array([lateral,height])
    if task=="poke":
        v,u=np.nonzero((r>g+40)&(r>b+36)&(z>.032)&(z<.05))
        if len(v)<80: return None
        seen=TOP.to_world([np.median(u),np.median(v)],np.median(depth[v,u]))
        return np.array([float((seen-goal)@normal),0.])
    if task=="tool":
        v,u=np.nonzero((b>r+22)&(z>.036)&(z<.045))
        if len(v)<80:
            return None
        seen=TOP.to_world([np.median(u),np.median(v)],np.median(depth[v,u]))
        # Nominal clearance between the shaft and block is 20 mm.
        return np.array([seen[1]-goal[1],0.])
    return None


def opening(box, depth):
    # Fit the near plane and find the enclosed void in it. The off-axis
    # camera observes the aperture that is hidden from the overhead camera.
    theta=box.yaw+np.pi/2
    axis=heading(theta)
    est=box.pos-axis*box.length
    v,u=np.nonzero((depth>.45)&(depth<1.12))
    points=SIDE.to_world(np.column_stack((u,v)),depth[v,u])
    s=(points-est)@axis
    keep=(abs(s)<.006)&(points[:,2]>.004)
    if keep.sum()<250:
        raise NotVisible("missing front wall")
    face=est+axis*np.median(s[keep])
    mask=np.zeros(depth.shape,np.uint8)
    mask[v[keep],u[keep]]=1
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    contours,h=cv2.findContours(mask,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    holes=[c for c,r in zip(contours,h[0]) if r[3]>=0 and cv2.contourArea(c)>135]
    if not holes:
        raise NotVisible("opening occluded")
    quad=max(holes,key=cv2.contourArea).reshape(-1,2)
    rays=SIDE.ray(quad)
    points=SIDE.eye+rays*(((face-SIDE.eye)@axis)/(rays@axis))[:,None]
    return (points.min(0)+points.max(0))/2,theta

