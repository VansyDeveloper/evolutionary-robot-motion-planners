"""Evaluator only. Exact state is isolated here. Policies live in program.py."""
import time
import numpy as np
import cv2
import gymnasium as gym
import torch
import mani_skill.envs
from vision import TOP, SIDE, Camera, NotVisible
from robot import Arm, camera, read
from program import perceive,run

IDS = dict(poke='PokeCube-v1',tool='PullCubeTool-v1',peg='PegInsertionSide-v1',
           stack='StackCube-v1',pyramid='StackPyramid-v1')
VIEW = Camera.at([.71,-.81,.67],[-.10,0.,.10],[0.,0.,1.],640,1.02)


class World:
    def __init__(self,task,noise=False):
        self.noise=noise
        torch.set_num_threads(1)
        self.task=task
        self.env=gym.make(IDS[task],obs_mode='none',reward_mode='none',
                          control_mode='pd_joint_pos',sim_backend='cpu',
                          reconfiguration_freq=0,render_mode='rgb_array').unwrapped
        self.cams=None

    def close(self):
        self.cams=None
        self.env.close()

    def reset(self,seed,video=False):
        e=self.env
        # Resetting poses alone left order-dependent contacts in pilot runs.
        self.cams=None
        self.arm=None
        e.reset(seed=seed,options={'reconfigure':True})
        self.scene=e.scene.sub_scenes[0]
        self.robot=e.agent.robot._objs[0]
        self.link=next(i for i,l in enumerate(self.robot.links) if l.name.endswith("panda_hand_tcp"))
        if self.cams is None:
            self.cams=[camera(self.scene,k,n) for k,n in [(TOP,"overhead"),(SIDE,"oblique")]]
        self.frames=[]
        self.video=camera(self.scene,VIEW,"film") if video else None
        self.touched=self.direct=self.held=False
        self.ticks=0
        self.residual_id=0
        self.seed=seed
        self.arm=Arm(self.robot,self.link,[-.615,0.,0.],self.tick,
                     dict(stack=100,pyramid=250,tool=100,peg=100,poke=50)[self.task])
        self.obj=self.env.l_shape_tool if self.task=="tool" else None
        self.arm.observe=self.overhead
        self.arm.events=[]
        self.fingers={"panda_leftfinger","panda_rightfinger"}
        # Retract the wrist out of the optical paths using the encoders.
        home=self.arm.last.copy()
        for k in (range(2,11,2) if self.task=='poke' else range(1,11)):
            q=home.copy()
            q[1]-=.82*min(1,k/8)
            q[0]+=.55*max(0,(k-2)/8)
            self.arm.command(q,False)

    def sense(self,cam,idx):
        color,depth=read(cam)
        if self.noise:
            rng=np.random.default_rng([self.seed,idx,2000])
            depth=np.where(depth>0,depth+np.float32(.002)*rng.standard_normal(depth.shape,dtype=np.float32),depth)
        return color,depth

    def overhead(self):
        self.scene.update_render()
        self.residual_id+=1
        return self.sense(self.cams[0],1+self.residual_id)

    def images(self):
        self.scene.update_render()
        return [self.sense(cam,i) for i,cam in enumerate(self.cams)]

    def tick(self):
        self.ticks+=1
        for _ in range(self.env.sim_freq//self.env.control_freq):
            self.scene.step()
            if self.task in ("tool","poke"):
                name="l_shape_tool" if self.task=="tool" else "peg"
                hook=False
                fingers=set()
                for pair in self.scene.get_contacts():
                    if not pair.points:
                        continue
                    a,b=[body.entity.name for body in pair.bodies]
                    if 'cube' in a or 'cube' in b:
                        other=b if 'cube' in a else a
                        if 'panda' in other:
                            self.direct=True
                        if name in other:
                            hook=True
                    if name in a or name in b:
                        fingers.update({a,b}&self.fingers)
                if len(fingers)==2:
                    self.held=True
                    if hook:
                        self.touched=True
        if self.video is not None:
            self.scene.update_render()
            self.frames.append(read(self.video)[0])

    def evaluate(self):
        e=self.env
        result=e.evaluate()
        native=bool(result["success"].item())
        success=native
        progress=0.
        if self.task=="tool":
            x,y,z=e.cube.pose.p[0].numpy()
            valid=self.touched and not self.direct and .012<z<.035
            success=bool(native and valid)
            progress=0.15*self.held+0.35*self.touched+0.4*float(np.clip((.25-x)/.5,0,1))*valid
            if self.direct:
                progress=0.
        elif self.task=="poke":
            cube=e.cube.pose.p[0].numpy()
            dist=np.linalg.norm(cube[:2]-e.goal_region.pose.p[0].numpy()[:2])
            success=bool(native and self.touched and not self.direct and .012<cube[2]<.035)
            progress=(.15*self.held+.35*self.touched+.4*float(np.clip((.10-dist)/.10,0,1))*self.touched)
            if self.direct: progress=0.
        elif self.task=="peg":
            pos=(e.box_hole_pose.inv()*e.peg_head_pose).p[0].numpy()
            grasp=bool(e.agent.is_grasping(e.peg).item())
            progress=.25*grasp+.55*np.exp(-np.linalg.norm(pos)/.12)+.1*np.exp(-np.linalg.norm(pos[1:])/.012)
        return bool(success),native,round(float(progress),5)

    def episode(self,p,seed,video=False):
        t=time.perf_counter()
        self.reset(seed,video)
        notes=[]
        error=""
        try:
            for stage in range(2 if self.task=='pyramid' else 1):
                if stage:
                    self.arm.move(np.array([-.31,.21,.38]),0.,False,14)
                obs=perceive(self.task,self.images(),stage)
                notes.extend(run(self.arm,self.task,obs,p))
        except NotVisible as exc:
            error=str(exc)
        success,native,progress=self.evaluate()
        if self.video is not None:
            self.scene.remove_camera(self.video)
            self.video=None
        return dict(seed=seed,success=success,native=native,progress=progress,
                    steps=self.ticks,ik=self.arm.faults,vision=error,notes=notes,
                    ends=self.arm.events,held=self.held,tool_contact=self.touched,direct=self.direct,
                    seconds=round(time.perf_counter()-t,5))

