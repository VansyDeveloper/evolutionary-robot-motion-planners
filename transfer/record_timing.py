"""Replay the same first success with a neutral nine-tick adjustment."""
from record import Replay,pose,media,hashlib
from series import read,pack,Skill
import timing,align
from pathlib import Path
import sys
def record(root,timed,dest):
    choices=read(root/'locked.json')['choices']
    p=choices['00/library/3']
    target=timing.bank(choices).index(Skill(**p))
    orig=read(timed/'zero-00.json.gz')[target]
    align.residual=timing.neutral
    w=Replay()
    try:
        r=w.trial(Skill(**p).program(),43000000,video=True)
        assert r==orig and len(w.trace)==len(w.frames)+1==r['steps']+1
        dest.mkdir(exist_ok=True,parents=True)
        f=dest/'zero.mp4'
        with media.get_writer(str(f),format='FFMPEG',mode='I',fps=20,codec='libx264',quality=9,
                              ffmpeg_log_level='error',output_params=['-threads','1','-movflags','+faststart']) as writer:
            for a in w.frames:writer.append_data(a)
        report=dict(task='PlugCharger-v1',hz=20,series=w.trace,
                    events=[dict(op=o,tick=200-left) for o,_,left in r['notes'] if o!='servo'],
                    video_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),source='zero-00.json.gz',block=0,
                    key='00/library/3',program=p,row=r,intervention='neutral')
        (dest/'zero.json').write_bytes(pack(report))
        print(r['distance'],r['steps'])
    finally:w.close()
if __name__=='__main__':record(*map(Path,sys.argv[1:]))
