"""Executable robot DSL. Inputs are estimates from perception and encoder readings."""
from dataclasses import dataclass,asdict
import numpy as np
from vision import heading, UP, upper, opening, read_residual


@dataclass(frozen=True)
class Program:
    ops: str
    y: int = 0       # local lateral offset, mm
    z: int = 0       # vertical offset in contact, mm
    grasp: int = 0   # offset along the part, mm
    lift: int = 0    # clearance change, mm
    slow: int = 0    # extra control ticks
    retry: bool = False
    servo: bool = False

    def __post_init__(self):
        if not (1<=len(self.ops)<=14 and set(self.ops)<=set("ASH PFRWOC".replace(" ",""))):
            raise ValueError(self.ops)
        for key,bound in dict(y=25,z=20,grasp=22,lift=55,slow=6).items():
            if abs(getattr(self,key))>bound:
                raise ValueError(key)

    def json(self):
        return asdict(self)


def perceive(task, images, phase=0):
    rgb,d = images[0]
    objs=upper(rgb,d,task)
    if task=="peg":
        part,box=objs
        hole,angle=opening(box,images[1][1])
        return part,hole,angle
    if task=="poke":
        rod,cube,mark=objs
        direction=mark.pos-cube.pos
        return rod,cube.pos,float(np.arctan2(direction[1],direction[0]))
    if task=="tool":
        return objs[0],objs[1].pos,0.
    if task=="stack":
        return objs[0],objs[1].pos+UP*.04,objs[1].yaw
    red,green,blue=objs
    if phase==0:
        return red,green.pos+np.array([.046,0,0]),0.
    return blue,(red.pos+green.pos)/2+UP*.04,0.


def anchors(task, observation, p):
    """Object-relative poses, independent of which order the program chooses."""
    part,goal,yaw = observation
    axis = heading(yaw)
    side = np.cross(UP,axis)
    along = p.grasp/1000
    bias = (p.y*side+p.z*UP)/1000
    if task=="peg":
        along -= .064
        gate = goal + (along-part.length-.023)*axis
        end = goal + (along+.001)*axis
    elif task=="poke":
        along-=.073
        gate=goal+(along-.120-.020-.024)*axis
        gate[2]=.026
        end=gate+.107*axis
    elif task=="tool":
        # CAD: the hook's inner face is 120 mm ahead of the nominal grasp.
        gate = goal + (along-.083)*axis - .065*side
        gate[2] = .033
        end = gate.copy()
        end[0] = -.235 + along
    else:
        gate,end = goal+.034*UP,goal.copy()
    src=part.pos+heading(part.yaw)*along
    high = max(gate[2]+.08, .162) + p.lift/1000
    if task=="poke":
        high=.100+p.lift/1000
    return {"S":(src,part.yaw), "A":(np.r_[src[:2],high],part.yaw),
            "H":(np.r_[gate[:2],high],yaw),"P":(gate+bias,yaw),
            "F":(end+bias,yaw),"R":(np.r_[end[:2],high],yaw)}


def run(arm, task, observation, program):
    """Execute through the narrow Arm interface. No world or reward queries."""
    poses=anchors(task,observation,program)
    closed = False
    notes=[]
    correction=np.zeros(3)
    for op in program.ops:
        if arm.left<=0:
            break
        if op in "OCW":
            if op!="W":
                closed=op=="C"
            arm.hold(closed, (4 if task=="poke" else 6) if op!="W" else (2 if task=="poke" else 3))
            if op=="C" and program.retry and arm.width()<.01:
                arm.hold(False,4)
                arm.move(*poses["S"],False,9)
                arm.hold(True,6)
        else:
            pos,ang=poses[op]
            speed={"F":17,"P":11,"S":10,"A":10,"R":10,"H":18}[op]
            if op=='P' and task=='peg':
                speed=14
            if op=="F" and task=="tool":
                speed=21
            if op=="F":
                pos=pos+correction
            if task=="poke":
                speed={"F":9,"P":5,"S":5,"A":5,"R":5,"H":6}[op]
                arm.move(pos,ang,closed,max(4,speed+program.slow))
            else:
                arm.move(pos,ang,closed,max(6,speed+program.slow))
        xyz=arm.xyz()
        error=poses[op][0]-xyz if op in poses else np.zeros(3)
        normal=np.cross(UP,heading(poses['P'][1]))
        if op=="P" and task in ("peg","tool","poke"):
            residual=read_residual(task, observation, arm.observe())
            if residual is not None:
                dy,dz=np.clip(residual,-.012,.012)
                if program.servo:
                    correction=dy*normal+dz*UP
                error=dy*normal+dz*UP
        arm.events.append(arm.left)
        notes.append((op,round(arm.width()*1000,1),round(float(error@normal)*1000,1),
                      round(float(error[2])*1000,1)))
    arm.hold(closed,arm.left if task=="poke" else 4)
    return notes

