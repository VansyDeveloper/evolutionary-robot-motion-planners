"""Blender 4.5, EEVEE. Render a matched pair from the same camera at each tick.
Only the view changes. The measured object transforms stay untouched.
"""
import argparse
import hashlib
import json
import shutil
import subprocess as sp
import sys
from pathlib import Path
import bpy
from mathutils import Vector

a=argparse.ArgumentParser()
a.add_argument('--blend',type=Path,required=True)
a.add_argument('--out',type=Path,required=True)
a.add_argument('--samples',type=int,default=24)
a.add_argument('--width',type=int,default=1920)
a.add_argument('--second-unit',action='store_true')
a.add_argument('--tracking',action='store_true')
a.add_argument('--check',action='store_true')
o=a.parse_args(sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.open_mainfile(filepath=str(o.blend.resolve()),use_scripts=False)
sc=bpy.context.scene
o.out.mkdir(exist_ok=True,parents=True)
label=o.blend.stem
raw=o.blend.parent/'raw'/(label+'.json')
assert sc['sha256']==hashlib.sha256(raw.read_bytes()).hexdigest()
info=json.loads(raw.read_text())
assert len(info['series'])==sc.frame_end+1
sc.render.resolution_x=o.width
sc.render.resolution_y=round(o.width*9/16)
sc.render.resolution_percentage=100
sc.render.engine='BLENDER_EEVEE_NEXT'
sc.eevee.taa_render_samples=o.samples
sc.render.use_persistent_data=True
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.compression=8
sc.render.image_settings.color_mode='RGB'
sc.render.film_transparent=False
sc.render.threads_mode='FIXED'
sc.render.threads=2

# The same static optical axis for the two insertion programs on the same scene.
def matched(base,name,stage):
    source=sc.objects[base]
    sc.frame_set(round(sc.frame_end*stage))
    loc=source.matrix_world.copy()
    view=source.copy()
    view.data=source.data.copy()
    view.animation_data_clear()
    view.name=name
    sc.collection.objects.link(view)
    view.matrix_world=loc
    view.data.dof.use_dof=False
    return view

views={}
if info['task']=='peg':
    views['Pair']=matched('Bench','Pair',0)
    views['Pair'].data.lens=48
    views['Macro']=matched('Detail','Macro',1)
    views['Macro'].data.lens=58
elif info['task']=='tool':
    views['Tool']=matched('Plan','Tool',0)
    views['Tool'].data.lens=55
    views['Tool'].location.x=.0

def render(i,cam,f):
    sc.camera=views[cam] if cam in views else sc.objects[cam]
    sc.frame_set(i)
    sc.render.filepath=str(f.resolve())
    bpy.ops.render.render(write_still=True)
    assert f.exists()

shots=[]
if info['task']=='peg':
    shots=[('Pair',0,sc.frame_end),('Macro',max(0,sc.frame_end-42),sc.frame_end)]
    if label.endswith('calibrated'):shots+=[('Hero',0,sc.frame_end),('Grip',16,40)]
elif info['task']=='tool':shots=[('Tool',0,sc.frame_end)]
else:shots=[('Hero',0,sc.frame_end)]
if o.second_unit:
    shots={'tool':[('Hero',0,100),('Detail',47,100)],'poke':[('Detail',10,50)],'peg':[('Bench',0,49)]}[info['task']]
if o.tracking:
    assert info['task']=='tool'
    target=matched('Detail','Follow',.9)
    target.data.lens=64
    for i in range(63,101):
        u=(i-63)/37
        # Camera on the open side of the hook. Smooth dolly keyed to recorded cube motion.
        x=sum(info['series'][min(100,max(0,i+j))]['cube'][0] for j in range(-5,6))/11
        focus=Vector((.85*x,-.025,.046))
        target.location=focus+Vector((.27-.24*u,.6,.54-.22*u))
        target.rotation_euler=(focus-target.location).to_track_quat('-Z','Y').to_euler()
        for key in ('location','rotation_euler'):target.keyframe_insert(key,frame=i)
    views['Follow']=target
    shots=[('Follow',63,100)]
manifest={}
for cam,first,last in shots:
    width=o.width if o.second_unit or o.tracking or cam in ('Grip','Hero') else min(1280,o.width)
    sc.render.resolution_x=width
    sc.render.resolution_y=round(width*9/16)
    dst=o.out/f'{label}-{cam}.mp4'
    if o.check:
        render((first+last)//2,cam,dst.with_suffix('.png'))
        continue
    # Use Blender's native image sequence encoder. The workers never save over a BLEND.
    tmp=dst.with_suffix('.work.mp4')
    meta=dst.with_suffix('.json')
    params=dict(camera=cam,first=first,last=last,width=width,
                samples=o.samples,trace=sc['sha256'],project=hashlib.sha256(o.blend.read_bytes()).hexdigest(),
                script=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    if dst.exists() and meta.exists() and json.loads(meta.read_text())==params:continue
    sc.camera=views[cam] if cam in views else sc.objects[cam]
    sc.render.image_settings.file_format='FFMPEG'
    sc.render.ffmpeg.format='MPEG4'
    sc.render.ffmpeg.codec='H264'
    sc.render.ffmpeg.constant_rate_factor='PERC_LOSSLESS'
    sc.render.ffmpeg.ffmpeg_preset='REALTIME'
    sc.render.ffmpeg.gopsize=10
    sc.render.ffmpeg.audio_codec='NONE'
    sc.render.use_file_extension=False
    sc.render.filepath=str(tmp.resolve())
    sc.frame_start=first
    sc.frame_end=last
    bpy.ops.render.render(animation=True)
    assert tmp.is_file(),tmp
    info=json.loads(sp.check_output([shutil.which("ffprobe") or "ffprobe","-v","error","-select_streams","v:0",
                "-show_entries","stream=width,height,nb_frames","-of","json",str(tmp)]))["streams"][0]
    assert int(info["nb_frames"])==last-first+1 and info["width"]==width,info
    tmp.replace(dst)
    meta.write_text(json.dumps(params,sort_keys=True))
    print('encoded',label,cam,first,last,flush=True)
