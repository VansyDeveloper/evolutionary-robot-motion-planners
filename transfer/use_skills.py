"""Call the stored routines as ordinary Python functions and inspect commands without a simulator."""
from dataclasses import replace
from library import load,extract,Skill
from policy import execute,np
from pathlib import Path
import json

def bind(skill):
    """Bind a portable sequence to the plug adapter. Pass a controller and perception output."""
    def run(arm,observation,*,grasp_mm=0,adjust=True):
        program=replace(skill,grasp=grasp_mm,servo=adjust).program()
        return execute(arm,observation,program)
    return run

def skills():
    return {s.ops:bind(s) for s in load()}

class Commands:
    """Collect intended arm requests in a dry run. No dynamics or success scoring."""
    def __init__(self):self.left=190;self.calls=[]
    def move(self,pos,yaw,closed,n):
        self.calls.append(('move',closed,n))
        self.left-=n
    def hold(self,closed,n):
        self.calls.append(('hold',closed,n))
        self.left-=n
    def width(self):return .03

def demo():
    assert extract()==json.loads(Path(__file__).with_name('skills.json').read_bytes())
    observation=(np.array([-.1,.08,.012]),0.,np.array([.08,0.,.1]),0.)
    functions=skills()
    for k in load():
        trace=Commands()
        log=functions[k.ops](trace,observation,adjust=False)
        assert ''.join(n[0] for n in log)==k.ops
        assert trace.calls[2]==('hold',True,6)
        assert trace.calls[-1]==('hold',True,6)
        assert all(c[1]==(i>=2) for i,c in enumerate(trace.calls))
        assert trace.calls[0][2]==15+k.slow
        assert trace.calls[-2][2]==24+k.slow
        print(k.ops,'extra ticks',k.slow,'durations',[v[2] for v in trace.calls])
if __name__=='__main__':demo()
