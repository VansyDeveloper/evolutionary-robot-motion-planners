"""Build the charger close-up in Blender 4.5. Import the existing rig, then assign every measured pose."""
from pathlib import Path
import sys,hashlib,json,math
import bpy
from mathutils import Vector,Quaternion,Matrix
D=Path(__file__).resolve().parent
label,destination=sys.argv[sys.argv.index('--')+1:]
dst=Path(destination).resolve()
src=D/'replay'/(label+'.json')
d=json.loads(src.read_bytes())
reference=D.parent/'film/peg-win-calibrated.blend'
bpy.ops.wm.open_mainfile(filepath=str(reference.resolve()),use_scripts=False)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.name='Charger • '+label
sc.unit_settings.system='METRIC'
sc.unit_settings.length_unit='MILLIMETERS'
sc.render.fps=d['hz']
sc.render.resolution_x=1920
sc.render.resolution_y=1080
sc.render.resolution_percentage=100
sc.frame_start=0
sc.frame_end=len(d['series'])-1
sc.timeline_markers.clear()
sc['source']=src.name
sc['sha256']=hashlib.sha256(src.read_bytes()).hexdigest()
sc['rig_source_sha256']=hashlib.sha256(reference.read_bytes()).hexdigest()
sc['program']=d['program']['ops']
sc['scene_id']=d['row']['seed']
sc['native_success']=d['row']['success']
if 'strict_success' in sc:del sc['strict_success']
props=next(c for c in bpy.data.collections if c.name.startswith('02 '))
rig=next(c for c in bpy.data.collections if c.name.startswith('04 '))
for c in (props,rig):
    for o in list(c.objects):
        if c==props or o.type not in ('LIGHT',):bpy.data.objects.remove(o,do_unlink=True)
def motion(o,k):
    assert k in d['series'][0]
    o.animation_data_clear()
    o['trace_key']=k
    o.rotation_mode='QUATERNION'
    last=None
    for j,tick in enumerate(d['series']):
        a=tick[k]
        rot=Quaternion(a[3:]).normalized()
        if last is not None and rot.dot(last)<0:rot.negate()
        last=rot
        o.location=a[:3]
        o.rotation_quaternion=rot
        for prop in ('location','rotation_quaternion'):o.keyframe_insert(prop,frame=j)
    for curve in o.animation_data.action.fcurves:
        for key in curve.keyframe_points:key.interpolation='LINEAR'
for o in list(sc.objects):
    if 'trace_key' in o:motion(o,o['trace_key'])
def body(k):
    o=bpy.data.objects.new(k,None);props.objects.link(o)
    o['element_id']=k;o.empty_display_size=.004
    motion(o,k)
    return o
def material(name,rgb,rough,metal):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    node=mat.node_tree.nodes['Principled BSDF']
    mat.diffuse_color=(*rgb,1.)
    node.inputs['Base Color'].default_value=mat.diffuse_color
    node.inputs['Metallic'].default_value=metal;node.inputs['Roughness'].default_value=rough
    return mat
blue=material('Insulated housing',(.011,.155,.505),.26,.26)
brass=material('Contact alloy',(.98,.45,.092),.24,.64)
ceramic=material('Ceramic',(.80,.81,.77),.35,.06)
inside=material('Port interior',(.009,.016,.025),.52,.05)
def piece(name,xyz,size,mat,parent,edge=0.):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o=bpy.context.object
    for c in list(o.users_collection):c.objects.unlink(o)
    props.objects.link(o)
    o.name=name;o.parent=parent;o.location=Vector(xyz)*.001
    o.data.transform(Matrix.Diagonal(tuple(v*.001 for v in size)+(1,)))
    o.data.materials.append(mat);o['element_id']=parent.name
    if edge>0:
        b=o.modifiers.new('Display bevel','BEVEL');b.width=edge*.001;b.segments=3
        o.modifiers.new('Face normals','WEIGHTED_NORMAL')
charger=body('charger')
piece('Housing',(-20,0,0),(40,30,24),blue,charger,.34)
for i in (-1,1):piece('Pin '+str(i),(8,i*7,0),(16,1.5,6.4),brass,charger,.035)
socket=body('receptacle')
for i in (-1,1):
    piece('Horizontal '+str(i),(-10,0,i*26.85),(20,100,46.3),ceramic,socket,.04)
    piece('Rim '+str(i),(-10,i*29.125,0),(20,41.75,7.4),ceramic,socket,.035)
    piece('Backing '+str(i),(-19.95,i*7,0),(.1,2.5,7.4),inside,socket)
piece('Divider',(-10,0,0),(20,11.5,7.4),ceramic,socket,.035)
# Optical display only. Model the prong gaps as open, without the renderer's dummy visual plugs.
row=d['series'][0];a=row['receptacle']
center=Vector(a[:3]);q=Quaternion(a[3:]).normalized()
X=q@Vector((-1.,0.,0.));Y=q@Vector((0.,-1.,0.));Z=Vector((0,0,1))
def cam(name,offset,target,lens):
    data=bpy.data.cameras.new(name);data.lens=lens;data.clip_start=.002;data.clip_end=50.
    o=bpy.data.objects.new(name,data);rig.objects.link(o);o['element_id']=name
    o.location=target+offset
    o.rotation_euler=(-offset).to_track_quat('-Z','Y').to_euler()
    return o
macro=cam('Contacts',-.104*X-.182*Y-.045*Z,center-.030*X+.003*Z,58)
cam('Side',-.023*X-.163*Y+.005*Z,center-.017*X,61)
cam('Low',-.091*X-.086*Y-.061*Z,center-.014*X,64)
cam('Bench',Vector([.24,-.73,.41]),Vector([-.04,0,.105]),54)
cam('Wide',Vector([1.16,-1.44,.74]),Vector([-.24,0,.323]),46)
for e in d['events']:sc.timeline_markers.new(e['op'],frame=e['tick'])
start=next(e['tick'] for e in d['events'] if e['op']=='P')
sc.camera=macro;sc.frame_set(start+8)
assert len([o for o in sc.objects if 'trace_key' in o])==13
sc.render.filepath='//output/'+label
dst.parent.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)
print('Created',dst,sc.frame_end,sc['native_success'])

