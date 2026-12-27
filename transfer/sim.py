"""Isolate simulation state and native evaluation. Only the evaluator can read object poses."""
from policy import *
import torch, gymnasium as gym, mani_skill.envs
from robot import Arm,camera,read
from world import World
VIEW=Camera.at([.47,-.53,.39],[-.01,0.,.06],[0.,0.,1.],640,.85)
class Plug(World):
    def __init__(self):
        torch.set_num_threads(1)
        self.task='plug'
        self.env=gym.make('PlugCharger-v1',obs_mode='none',reward_mode='none',
                   control_mode='pd_joint_pos',sim_backend='cpu',reconfiguration_freq=0,
                   render_mode='rgb_array').unwrapped
        self.cams=None
    def reset(self,seed,video=False):
        self.cams=None;self.arm=None;self.video=None
        self.env.reset(seed=seed,options={'reconfigure':True})
        self.scene=self.env.scene.sub_scenes[0]
        self.robot=self.env.agent.robot._objs[0]
        self.link=next(i for i,l in enumerate(self.robot.links) if l.name.endswith('panda_hand_tcp'))
        self.cams=[camera(self.scene,TOP,'roof'),camera(self.scene,UNDER,'table')]
        self.frames=[]
        self.video=camera(self.scene,VIEW,'film') if video else None
        self.ticks=0
        self.arm=Arm(self.robot,self.link,[-.615,0.,0.],self.tick,200)
        q0=self.arm.last.copy()
        for k in range(1,11):
            q=q0.copy()
            q[1]-=.82*min(1,k/8)
            q[0]+=.55*max(0,(k-2)/8)
            self.arm.command(q,False)
        self.scene.update_render()
        def under():
            self.scene.update_render()
            return read(self.cams[1])[1]
        self.arm.inspect=under
        return read(self.cams[0])
    def error(self):
        e=self.env
        pos=(e.goal_pose.inv()*e.charger.pose).p[0].numpy()*1000
        angle=float(e.evaluate()['obj_to_goal_angle'].item())
        return [round(float(v),3) for v in [*pos,angle*1000]]
    def trial(self,p,seed,video=False,debug=False):
        rgb,depth=self.reset(seed,video)
        hist=[];notes=[];error=''
        if debug:self.images0=(rgb,depth)
        def trace(op):
            hist.append([op,*self.error(),round(1000*self.arm.width(),1)])
            if op=='P' and hasattr(self,'inspect'):
                self.scene.update_render()
                c,d=read(self.cams[1])
                self.inspect(c,d,obs,self.arm.xyz(),self.env.charger.pose.to_transformation_matrix()[0].numpy(),
                             self.env.goal_pose.to_transformation_matrix()[0].numpy())
        try:
            obs=perceive(depth)
            if debug:
                self.debug=obs
                trace('start')
            notes=execute(self.arm,obs,p,trace if debug else None)
        except NotVisible as ex:error=str(ex)
        info=self.env.evaluate()
        if self.video is not None:
            self.scene.remove_camera(self.video);self.video=None
        return dict(seed=seed,success=bool(info['success'].item()),distance=round(float(info['obj_to_goal_dist'].item())*1000,5),
                  angle=round(float(info['obj_to_goal_angle'].item()),7),steps=self.ticks,ik=self.arm.faults,
                  vision=error,notes=notes,relative=self.error(),trace=hist)

