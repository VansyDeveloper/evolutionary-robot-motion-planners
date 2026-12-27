"""Reopen the saved project with automatic scripts disabled. Measure all keyframe errors."""
import argparse, hashlib, json, math, sys
from pathlib import Path
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector, Quaternion

p=argparse.ArgumentParser()
p.add_argument('--blend',type=Path,required=True)
p.add_argument('--raw',type=Path,default=Path('demo/raw'))
p.add_argument('--output',type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
sc_hash=hashlib.sha256(a.blend.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(a.blend.resolve()),use_scripts=False)
sc=bpy.context.scene
f=a.raw/sc['source']
data=json.loads(f.read_text())
assert sc['sha256']==hashlib.sha256(f.read_bytes()).hexdigest()
obs=[o for o in sc.objects if 'trace_key' in o]
assert len(obs)==13 and len(set(o['trace_key'] for o in obs))==13
assert sc.render.fps==20 and sc.frame_start==0 and sc.frame_end+1==len(data['series'])
dp=da=0.
for tick,row in enumerate(data['series']):
    sc.frame_set(tick)
    for o in obs:
        actual=o.matrix_world
        ref=row[o['trace_key']]
        dp=max(dp,math.dist(list(actual.translation),ref[:3]))
        q=list(actual.to_quaternion())
        r=ref[3:]
        dot=sum(x*y for x,y in zip(q,r))/(math.hypot(*q)*math.hypot(*r))
        da=max(da,math.degrees(2*math.acos(min(1.,abs(dot)))))
assert dp<1.e-5 and da<.001,(dp,da)
# Detail should show the hole entrance or the cube at the onset of the stroke.
mid=next(e['tick'] for e in data['events'] if e['op']=='P' and e['tick']>next(
    x['tick'] for x in data['events'] if x['op']=='C'))
sc.frame_set(mid)
row=data['series'][mid]
if data['task']=='peg':
    _,y,z=data['spec']['hole']
    v=Vector(row['box'][:3])+Quaternion(row['box'][3:]) @ Vector((-data['spec']['half'][0],y,z))
else:v=Vector(row['cube'][:3])
center=world_to_camera_view(sc,sc.objects['Detail'],v)
assert .02<center.x<.98 and .02<center.y<.98 and center.z>0,center
r=dict(blend=a.blend.name,source=f.name,source_sha256=sc['sha256'],blend_sha256=sc_hash,
       hz=20,last_tick=sc.frame_end,tracks=len(obs),samples=len(obs)*len(data['series']),
       max_position_error_m=dp,max_angle_error_deg=da,
       detail_target_at_approach=list(center)[:2],visual_meshes={
       o.name:o['visual_sha256'] for o in obs if 'visual_sha256' in o})
assert hashlib.sha256(a.blend.read_bytes()).hexdigest()==sc_hash
a.output.parent.mkdir(exist_ok=True,parents=True)
a.output.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
print('VERIFIED',r['samples'],dp,da,center)
