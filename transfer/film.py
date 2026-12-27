"""Reopen one measured Blender scene, check every transform, then render a view or stream."""
from pathlib import Path
import sys,hashlib,json,math
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
D=Path(__file__).resolve().parent
source,output,mode,view,width,samples,*span=sys.argv[sys.argv.index('--')+1:]
f=Path(source).resolve(); output=Path(output).resolve()
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
original=digest(f)
bpy.ops.wm.open_mainfile(filepath=str(f),use_scripts=False)
sc=bpy.context.scene
sc.camera=sc.objects[view.split('+')[0]]
src=D/'replay'/sc['source']
data=json.loads(src.read_bytes())
assert sc['sha256']==digest(src)
assert sc['rig_source_sha256']==digest(D.parent/'film/peg-win-calibrated.blend')
tracks={o['trace_key']:o for o in sc.objects if o.get('trace_key')}
assert len(tracks)==13 and len(data['series'])==sc.frame_end+1 and sc.render.fps==20
assert all('element_id' in o for o in sc.objects if o.type=='MESH')
dp=da=0.
for tick,row in enumerate(data['series']):
    sc.frame_set(tick)
    for k,o in tracks.items():
        mat=o.matrix_world
        ref=row[k]
        dp=max(dp,math.dist(mat.translation,ref[:3]))
        p=list(mat.to_quaternion());q=ref[3:]
        c=sum(a*b for a,b in zip(p,q))/(math.hypot(*p)*math.hypot(*q))
        da=max(da,math.degrees(2*math.acos(min(1,abs(c)))))
assert dp<1.e-5 and da<.001,(dp,da)
start=next(x['tick'] for x in data['events'] if x['op']=='P')
if any(note[0]=='servo' and note[1] is not None for note in data['row']['notes']):start-=9
last=sc.frame_end
center=world_to_camera_view(sc,sc.camera,Vector(row['receptacle'][:3]))
assert .01<center.x<.99 and .01<center.y<.99 and center.z>0
output.parent.mkdir(exist_ok=True,parents=True)
sc.render.resolution_x=int(width);sc.render.resolution_y=round(int(width)*9/16)
sc.render.engine='BLENDER_EEVEE_NEXT'
sc.eevee.taa_render_samples=int(samples);sc.render.use_persistent_data=True
sc.render.threads_mode='FIXED';sc.render.threads=2
sc.render.film_transparent=False
sc.render.filepath=str(output)
if mode=='check':
    result=dict(file=f.name,blend_sha256=original,source_sha256=digest(src),tracks=len(tracks),
                steps=last,samples=len(tracks)*(last+1),max_position_error_m=dp,max_angle_error_deg=da,
                start=start,active_view=view,projected_center=list(center))
    output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
elif mode=='clip':
    sc.render.image_settings.file_format='FFMPEG'
    sc.render.ffmpeg.format='MPEG4'
    sc.render.ffmpeg.codec='H264'
    sc.render.ffmpeg.constant_rate_factor='PERC_LOSSLESS'
    sc.render.ffmpeg.ffmpeg_preset='REALTIME'
    sc.render.ffmpeg.gopsize=10
    sc.render.ffmpeg.audio_codec='NONE'
    sc.render.use_file_extension=False
    sc.frame_start=start if view not in ('Wide','Bench') else 0
    if span:
        first,stop=map(int,span)
        assert sc.frame_start<=first<stop<=sc.frame_end
        sc.frame_start=first
        sc.frame_end=stop
    bpy.ops.render.render(animation=True)
else:
    sc.render.image_settings.file_format='PNG'
    sc.render.use_file_extension=False
    for cam in view.split('+'):
        sc.camera=sc.objects[cam]
        for offset in ([0,37,68,92,start,last] if cam in ('Wide','Bench') else [0,10,20,last-start]):
            sc.frame_set(offset if cam in ('Wide','Bench') else start+offset)
            sc.render.filepath=str(output.with_name(output.stem+'-'+cam+'-'+str(offset)+'.png'))
            bpy.ops.render.render(write_still=True)
assert digest(f)==original
print('Verified',len(tracks)*(last+1),dp,da)

