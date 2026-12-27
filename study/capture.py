"""Record verified matched interventions or held-out exemplars without changing the controller."""
from pathlib import Path
import argparse
import imageio_ffmpeg
import numpy as np
from design import TASKS, METHODS, LABELS, N, BUDGET, Program, read, save, normalized
from world import World


def select(task, root, kind='block', limit=N):
    if kind=='block':
        first=positive=None
        for trial in range(limit):
            path=root/f'{task}-{trial:02}-checks'/'probe.json.gz'
            r=read(path)
            for i,group in enumerate(zip(*r['rows'],strict=True)):
                entry=(path,list(zip(LABELS,r['programs'],group,strict=True)))
                wins=sum(row['success'] for row in group)
                first=first or entry
                if 0<wins<4: return entry
                if wins==4: positive=positive or entry
        return positive or first
    # Prefer Adaptive for standalone test examples, then the other arms in reverse order.
    # A missing file fails closed so a partial release cannot silently change the example.
    for m in reversed(METHODS):
        for trial in range(limit):
            path=root/f'{task}-{trial:02}-{m}'/'test.json.gz'
            r=read(path)
            for row in r['rows']:
                if row['success']==(kind=='success') and row['steps']>25:
                    return path,[(kind,r['program'],row)]
    raise LookupError((task,kind))


class Recorder(World):
    def reset(self,*a,**kw):
        self.series=[]
        self.contact={}
        super().reset(*a,**kw)
        self.spec={}
        if self.task=='peg':
            self.spec=dict(half=self.env.peg_half_sizes[0].tolist(),
                           hole=self.env.box_hole_offsets.p[0].tolist(),
                           radius=self.env.box_hole_radii[0].item())

    def pose(self):
        state={'q':self.robot.get_qpos().tolist()}
        for link in self.robot.links:
            if 'panda_' in link.name:
                pose=link.pose
                state[link.name]=pose.p.tolist()+pose.q.tolist()
        for attr in dict(peg=('peg','box'),tool=('l_shape_tool','cube'),
                         poke=('peg','cube','goal_region'))[self.task]:
            state[attr]=getattr(self.env,attr).pose.raw_pose[0].tolist()
        self.series.append(state)

    def tick(self):
        if self.ticks==0: self.pose()
        super().tick()
        self.pose()
        if self.held: self.contact.setdefault('held',self.ticks)
        if self.touched: self.contact.setdefault('touch',self.ticks)
        if self.direct: self.contact.setdefault('direct',self.ticks)

    def record(self, path, source, program, row):
        r=normalized(self.episode(Program(**program),row['seed'],video=True))
        if r!=row:
            raise RuntimeError((str(source),row,r))
        assert self.env.control_freq==20 and len(self.series)==len(self.frames)+1==r['steps']+1
        ticks=[BUDGET[self.task]-k for k in r['ends']]
        events=[dict(op=n[0],tick=t) for n,t in zip(r['notes'],ticks,strict=True)]
        save(path.with_suffix('.json'),dict(task=self.task,source=source.as_posix(),
             program=program,row=r,hz=self.env.control_freq,events=events,contact=self.contact,
             spec=self.spec,series=self.series))
        video=imageio_ffmpeg.write_frames(str(path.with_suffix('.mp4')),(640,640),fps=20,
                    codec='libx264',pix_fmt_in='rgb24',pix_fmt_out='yuv420p',
                    output_params=['-threads','1','-crf','15','-g','10','-movflags','+faststart'])
        video.send(None)
        for f in self.frames:video.send(np.ascontiguousarray(f[:,:,:3]))
        video.close()
        print(path.name,source,r['seed'],r['success'],r['steps'],self.contact,program['ops'],flush=True)


def main():
    a=argparse.ArgumentParser()
    a.add_argument('--root',type=Path,default=Path('runs'))
    a.add_argument('--out',type=Path,default=Path('demo/raw'))
    a.add_argument('--tasks',nargs='+',choices=TASKS,default=TASKS)
    a.add_argument('--kind',nargs='+',choices=['block','success','failure'],default=['block'])
    a.add_argument('--pilot',action='store_true')
    args=a.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    for task in args.tasks:
        world=Recorder(task)
        try:
            for kind in args.kind:
                source,cases=select(task,args.root,kind,1 if args.pilot else N)
                for label,p,r in cases:
                    world.record(args.out/f'{task}-{label}',source,p,r)
        finally: world.close()


if __name__=='__main__': main()
