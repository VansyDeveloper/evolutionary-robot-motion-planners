"""Replay a preselected charger success and failure, with an additional same-scene feedback pair."""
import argparse,json,hashlib,sys
from pathlib import Path
import imageio.v2 as media
from sim import Plug,np,cv2
from series import read,Skill,R,pack
def pose(x):
    return np.r_[x.p,x.q].astype(float).tolist()
class Replay(Plug):
    def snap(self):
        x={'q':self.robot.get_qpos().astype(float).tolist()}
        for k in self.robot.links:
            x[k.name]=pose(k.pose)
        for name in ['charger','receptacle']:
            x[name]=pose(getattr(self.env,name)._objs[0].pose)
        return x
    def tick(self):
        if not self.ticks:self.trace=[self.snap()]
        super().tick()
        self.trace.append(self.snap())
def choose(folder):
    entries=read(folder/'locked.json')['choices']
    result={}
    for i in range(R):
        key=f'{i:02}/library/3';off=f'{i:02}/off/3'
        for j in range(96):
            path=folder/f'test-{j:02}.json.gz'
            if not path.exists():raise ValueError('Wait for the complete locked test.')
            r=read(path)
            def get(k):
                index=r['assign'][k]
                assert r['bank'][index]==entries[k]
                return dict(source=path.name,block=i,key=k,program=entries[k],row=r['rows'][index])
            on=get(key)
            result.setdefault('success' if on['row']['success'] else 'failure',on)
            if on['row']['success'] and not get(off)['row']['success'] and 'disabled' not in result:
                result['disabled']=get(off)
                if result.get('success')!=on:result['enabled']=on
            if all(k in result for k in ('success','failure','disabled')):return result
    return result
def capture(folder,dest):
    cases=choose(folder)
    dest.mkdir(parents=True,exist_ok=True)
    w=Replay()
    try:
        for label,s in cases.items():
            prior=s['row']
            k=Skill(**s['program'])
            r=w.trial(k.program(),prior['seed'],video=True)
            assert r==prior,(r,prior)
            assert len(w.trace)==r['steps']+1 and len(w.frames)==r['steps']
            f=dest/(label+'.mp4')
            with media.get_writer(str(f),format='FFMPEG',mode='I',fps=20,codec='libx264',quality=9,
                                  ffmpeg_log_level='error',output_params=['-threads','1','-movflags','+faststart']) as writer:
                for a in w.frames:writer.append_data(a)
            report=dict(task='PlugCharger-v1',hz=20,series=w.trace,events=[dict(op=o,tick=200-left) for o,_,left in r['notes'] if o!='servo'],
                        video_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),**s)
            (dest/(label+'.json')).write_bytes(pack(report))
            print(label,s['block'],prior['seed'],prior['steps'],prior['success'],prior['distance'],prior['angle'],flush=True)
    finally:w.close()
if __name__=='__main__':
    assert __debug__
    capture(Path(sys.argv[1]),Path(sys.argv[2]))

