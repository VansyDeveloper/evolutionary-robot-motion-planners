"""CPU checks for the principles, tabulated results and measured replays."""
from pathlib import Path
import hashlib,subprocess,sys,json,zipfile,math
from analysis_transfer import batch,compare,D
from inspection import measure

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def verify():
    assert __debug__,'Run without -O'
    for check in ('use_skills.py','analysis_transfer.py','recount_transfer.py'):
        subprocess.run([sys.executable,'-B',check],cwd=D,check=True)
    compare(measure(),json.loads((D/'tables/inspection.json').read_bytes()))
    with zipfile.ZipFile(D/'observations.zip') as archive:
        wanted={}
        for i in range(16):
            for j in range(96):
                file=f'test-{j:02}.json.gz'
                x=batch(archive,file)
                def example(name):
                    k=f'{i:02}/{name}/3'
                    a=x['assign'][k]
                    return dict(source=file,block=i,key=k,program=x['bank'][a],row=x['rows'][a])
                on=example('library')
                ok=on['row']['success']
                wanted.setdefault('success' if ok else 'failure',on)
                if ok and 'disabled' not in wanted and not example('off')['row']['success']:
                    wanted['disabled']=example('off')
                    if on!=wanted['success']:wanted['enabled']=on
                if len(wanted)>=3 and {'disabled','failure','success'}<=wanted.keys():break
            else:continue
            break
    with zipfile.ZipFile(D/'timing.zip') as z:
        first=batch(z,'zero-00.json.gz')[0]
        assert first['steps']==wanted['success']['row']['steps']
        wanted['zero']=dict(wanted['success'],row=first,intervention='neutral',source='zero-00.json.gz')
        def trace(label):return json.loads((D/'replay'/(label+'.json')).read_bytes())['series']
        assert trace('zero')[:118]==trace('success')[:118]==trace('disabled')[:118]
    assert set(wanted)=={f.stem for f in (D/'replay').glob('*.json')}
    poses=0
    for n,record in wanted.items():
        f=D/'replay'/(n+'.json')
        x=json.loads(f.read_bytes())
        for key,r in record.items():assert x[key]==r
        assert x['task']=='PlugCharger-v1' and x['hz']==20
        assert x['video_sha256']==sha(f.with_suffix('.mp4'))
        assert len(x['series'])==x['row']['steps']+1
        assert x['events']==[dict(op=op,tick=200-left) for op,_,left in x['row']['notes'] if op!='servo']
        last=x['series'][-1]
        plug=last['charger'];socket=last['receptacle']
        # The desired orientation is the fixture frame rotated by pi about its z axis.
        w,i,j,k=socket[3:]
        a=plug[3:];b=(-k,j,-i,w)
        cos_half=abs(sum(t*u for t,u in zip(a,b)))/(math.hypot(*a)*math.hypot(*b))
        rotation=2*math.acos(min(1.,cos_half))
        distance=1000*math.dist(plug[:3],socket[:3])
        assert abs(distance-x['row']['distance'])<.00002
        assert abs(rotation-x['row']['angle'])<.000001
        assert (distance<=5 and rotation<=.2)==x['row']['success']
        if n in ('success','enabled','disabled','zero'):
            qa=json.loads((D/(n+'-qa.json')).read_bytes())
            assert qa['source_sha256']==sha(f) and qa['blend_sha256']==sha(D/(n+'.blend'))
            assert qa['tracks']==13 and qa['steps']==x['row']['steps']
            assert qa['samples']==13*len(x['series'])
            assert qa['max_position_error_m']<1.e-5 and qa['max_angle_error_deg']<.001
            poses+=qa['samples']
    print('Final positions, angles and predicates match all recorded replays.')
    print('Verified vision measurements,',len(wanted),'replays and Blender audit reports for',poses,'transforms.')
if __name__=='__main__':verify()
