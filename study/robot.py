"""SAPIEN adapter for real RGB-D, encoder feedback, IK and drive targets."""
import math
import cv2
import numpy as np
import sapien
from vision import TOP,SIDE,Camera


def rotation(yaw):
    c,s=math.cos(yaw),math.sin(yaw)
    return np.array([[c,s,0],[s,-c,0],[0,0,-1.]])


def camera(scene,cal,name):
    mat=np.eye(4)
    mat[:3,3]=cal.eye
    mat[:3,:3]=cal.axes[:,[2,0,1]]*[1,-1,-1]
    cam=scene.add_camera(name,cal.size,cal.size,cal.fov,.01,4)
    cam.set_pose(sapien.Pose(mat))
    return cam


def read(cam):
    cam.take_picture()
    rgb=cam.get_picture("Color")[:,:,:3].copy()
    # Read only optical z. The fourth channel is discarded.
    depth=-cam.get_picture("PositionSegmentation")[:,:,2].astype(np.float32)/1000
    return rgb,depth


class Arm:
    """Fixed-base kinematics. Only encoder and actuator access is exposed to DSL."""
    def __init__(self,robot,link,base,tick,budget):
        self.robot=robot
        self.link=link
        self.base=np.array(base)
        self.tick=tick
        self.left=budget
        self.kin=robot.create_pinocchio_model()
        self.joints=robot.get_active_joints()
        self.limits=robot.get_qlimits()[:7]
        self.last=robot.get_qpos()[:7].copy()
        self.faults=0

    def width(self):
        return float(self.robot.get_qpos()[-2:].sum())

    def xyz(self):
        self.kin.compute_forward_kinematics(self.robot.get_qpos())
        return self.kin.get_link_pose(self.link).p+self.base

    def command(self,joints,closed):
        if self.left==0:
            return
        for joint,x in zip(self.joints[:7],joints):
            joint.set_drive_target(float(x))
        for joint in self.joints[7:]:
            joint.set_drive_target(-.01 if closed else .04)
        self.tick()
        self.left-=1
        self.last=joints

    def hold(self,closed,n):
        for _ in range(min(n,self.left)):
            self.command(self.last,closed)

    def ik(self,pos,yaw,q):
        goal=np.eye(4)
        goal[:3,3]=pos-self.base
        goal[:3,:3]=rotation(yaw)
        out,ok,err=self.kin.compute_inverse_kinematics(
            self.link,sapien.Pose(goal),initial_qpos=q,
            active_qmask=np.array([1]*7+[0,0],dtype=np.int32),
            eps=.0001,max_iterations=120)
        return out, bool(ok and np.all(out[:7]>=self.limits[:,0]) and
                         np.all(out[:7]<=self.limits[:,1]))

    def move(self,pos,ang,closed,steps):
        if not self.left:
            return
        q=self.robot.get_qpos()
        self.kin.compute_forward_kinematics(q)
        current=self.kin.get_link_pose(self.link).to_transformation_matrix()
        if current[:2,0]@rotation(ang)[:2,0]<0:
            ang+=math.pi
        goal,ok=self.ik(pos,ang,q)
        if not ok and not closed:
            other,valid=self.ik(pos,ang+math.pi,q)
            if valid:
                goal,ok,ang=other,valid,ang+math.pi
        if not ok:
            self.faults+=1
            self.hold(closed,steps)
            return
        start=self.last.copy()
        n=max(3,steps-3)
        # Interpolate short Cartesian strokes to avoid arching at contact.
        origin=self.xyz()
        linear=closed and np.linalg.norm(origin-pos)<.43 and current[:2,0]@rotation(ang)[:2,0]>.996
        for k in range(1,min(n,self.left)+1):
            t=k/n
            r=t*t*(3-2*t)
            if linear:
                mid,valid=self.ik(origin*(1-r)+pos*r,ang,q)
                if valid:
                    q=mid
                    self.command(mid[:7],closed)
                    continue
            self.command(start*(1-r)+goal[:7]*r,closed)
        self.hold(closed,steps-n)

