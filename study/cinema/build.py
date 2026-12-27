"""Blender 4.5. Import ManiSkill visual meshes, then key the measured world poses at 20 Hz."""
import argparse, sys, json, math, hashlib
from pathlib import Path
import bpy
from mathutils import Vector, Matrix, Quaternion

p=argparse.ArgumentParser()
p.add_argument('--trace',type=Path,required=True)
p.add_argument('--meshes',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
opt=p.parse_args(sys.argv[sys.argv.index('--')+1:])
d=json.loads(opt.trace.read_text())
task,series=d['task'],d['series']
ticks=len(series)-1
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name=opt.trace.stem
sc.unit_settings.system='METRIC'
sc.unit_settings.length_unit='MILLIMETERS'
sc.frame_start=0
sc.frame_end=ticks
sc.render.fps=d['hz']
sc.render.resolution_x=1920
sc.render.resolution_y=1080
sc.render.resolution_percentage=100
sc.render.engine='CYCLES'
sc.cycles.samples=10
sc.cycles.max_bounces=4
sc.cycles.use_denoising=True
sc.render.use_persistent_data=True
sc.render.image_settings.file_format='PNG'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.25
sc['source']=opt.trace.name
sc['sha256']=hashlib.sha256(opt.trace.read_bytes()).hexdigest()
sc['program']=d['program']['ops']
sc['scene_id']=d['row']['seed']
sc['strict_success']=d['row']['success']
bpy.context.preferences.filepaths.save_version=0
sc.world=bpy.data.worlds.new('Midnight')
sc.world.use_nodes=True
sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(.092,.133,.206,1)
sc.world.node_tree.nodes.get('Background').inputs[1].default_value=.32


def collection(name):
    col=bpy.data.collections.new(name)
    sc.collection.children.link(col)
    return col


arm=collection('01   PANDA   /   measured rigid links')
props=collection('02   CONTACT   /   measured objects')
stage=collection('03   SET   /   display only')
rig=collection('04   PHOTOGRAPHY')


def attach(o,name,col,mat=None,parent=None):
    if col not in list(o.users_collection):
        col.objects.link(o)
    for c in list(o.users_collection):
        if c!=col:c.objects.unlink(o)
    o.name=name
    o['element_id']=parent.get('element_id') if parent else name
    if mat:
        o.data.materials.append(mat)
    if parent:o.parent=parent
    return o


def shader(name,hexcolor,rough=.32,metal=0.,light=0.):
    m=bpy.data.materials.new(name)
    rgb=tuple((int(hexcolor[k:k+2],16)/255.)**2.2 for k in (0,2,4))+(1.,)
    m.diffuse_color=rgb
    m.use_nodes=True
    node=m.node_tree.nodes['Principled BSDF']
    for k,v in {'Base Color':rgb,'Metallic':metal,'Roughness':rough}.items():
        node.inputs[k].default_value=v
    if light:
        node.inputs['Emission Color'].default_value=rgb
        node.inputs['Emission Strength'].default_value=light
    return m


ivory=shader('Ceramic   /   frost','edf1f0',.26,.17)
carbon=shader('Joints   /   graphite','202934',.26,.50)
rubber=shader('Grip   /   elastomer','192126',.48)
cyan=shader('Guide   /   ice','42e5d7',.23,.42,.55)
blue=shader('Tool   /   cobalt','2584dd',.24,.50)
gold=shader('Socket   /   champagne','e3b46d',.29,.5)
orange=shader('Contact   /   vermilion','ff6027',.26,.15,.07)
red=shader('Target   /   carmine','e84438',.38)
white=shader('Target   /   alabaster','fcf4de',.32)
plate=shader('Plate   /   midnight','253544',.34,.38)
rail=shader('Edge   /   tungsten','415768',.27,.74)
titanium=shader('Fasteners   /   satin','82959d',.24,.71)
ink=shader('Etched   /   grid','405263',.34,.48)
dark=shader('Cyclorama   /   deep blue','121d2c',.66)


def animate(o,key):
    key=next(k for k in series[0] if k==key or k.endswith('_'+key))
    o['trace_key']=key
    o.rotation_mode='QUATERNION'
    prev=None
    for i,sample in enumerate(series):
        pos=sample[key]
        q=Quaternion(pos[3:]).normalized()
        if prev is not None and q.dot(prev)<0:q.negate()
        o.location=pos[:3]
        o.rotation_quaternion=q
        for path in ('location','rotation_quaternion'):o.keyframe_insert(path,frame=i)
        prev=q
    for f in o.animation_data.action.fcurves:
        for pt in f.keyframe_points:pt.interpolation='LINEAR'


def panda(name):
    fn='finger' if name.endswith('finger') else name
    path=opt.meshes/(fn+'.glb')
    before=set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(path.resolve()),import_pack_images=True)
    obj,=[o for o in sc.objects if o not in before and o.type=='MESH']
    bpy.context.view_layer.update()
    # GLTF importer maps glTF Y to Blender Z. These files are referenced from a Z-up
    # URDF, so undo exactly that basis change after applying the GLB node transform.
    M=Matrix.Rotation(-math.pi/2,4,'X') @ obj.matrix_world
    if name=='rightfinger':M=Matrix.Rotation(math.pi,4,'Z') @ M
    obj.data.transform(M)
    obj.parent=None
    obj.matrix_world=Matrix.Identity(4)
    attach(obj,'panda_'+name,arm)
    obj['visual_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    for slot in obj.material_slots:
        key=slot.material.name.lower()
        slot.material=ivory if 'whtie' in key else (rubber if fn=='finger' else carbon) if 'black' in key else cyan
    animate(obj,'panda_'+name)


for name in [f'link{i}' for i in range(8)]+['hand','leftfinger','rightfinger']:
    panda(name)


def finish(o,r):
    if r:
        m=o.modifiers.new('Machined edge','BEVEL')
        m.width=r
        m.segments=4
        m.harden_normals=True
        m.limit_method='ANGLE'
        o.modifiers.new('Face normals','WEIGHTED_NORMAL')
    return o


def cube(name,pt,size,m,r=.002,pa=None):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pt)
    o=attach(bpy.context.object,name,props if pa else stage,m,pa)
    o.data.transform(Matrix.Diagonal((*size,1.)))
    return finish(o,r)


def cylinder(name,pt,r,h,m,bev=0,pa=None,n=80):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r,depth=h,location=pt)
    return finish(attach(bpy.context.object,name,props if pa else stage,m,pa),bev)


def body(k):
    root=attach(bpy.data.objects.new(k,None),k,props)
    root.empty_display_size=.01
    animate(root,k)
    return root


def prism(name,xy,h,m,pa):
    n=len(xy)
    v=[(x,y,z) for z in (-h/2,h/2) for x,y in xy]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces+=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(v,[],faces)
    return finish(attach(bpy.data.objects.new(name,mesh),name,props,m,pa),.0014)


if task=='peg':
    L,r,_=d['spec']['half']
    R=d['spec']['radius']
    _,y,z=d['spec']['hole']
    peg=body('peg')
    cube('Insert / nose',(L/2,0,0),(L,2*r,2*r),orange,.0008,peg)
    cube('Insert / grip',(-L/2,0,0),(L,2*r,2*r),ivory,.0008,peg)
    socket=body('box')
    # One continuous manifold. The four corner pairs define a square tunnel.
    mesh=bpy.data.meshes.new('Socket')
    v=[(x,Y+u*w,Z+v*w) for x in (-L,L) for Y,Z,w in [(0,0,L),(y,z,R)]
       for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    faces=[]
    for i in range(4):
        j=(i+1)%4
        faces.extend([(i,j,j+8,i+8),(4+j,4+i,12+i,12+j),
                      (j,i,4+i,4+j),(8+i,8+j,12+j,12+i)])
    mesh.from_pydata(v,[],faces)
    finish(attach(bpy.data.objects.new('Socket',mesh),'Socket',props,gold,socket),.0013)
    for i in (-1,1):
        for j in (-1,1):
            cube(f'Registration Y {i} {j}',(-L-.00006,y+i*(R+.006),z+j*(R+.011)),
                 (.0001,.011,.0014),orange,0,socket)
            cube(f'Registration Z {i} {j}',(-L-.00006,y+i*(R+.011),z+j*(R+.006)),
                 (.0001,.0014,.011),orange,0,socket)
else:
    cube('Workpiece',(0,0,0),(.04,)*3,orange,.0018,body('cube'))
    if task=='tool':
        prism('Hook',[(0,-.025),(.2,-.025),(.2,.1),(.15,.1),(.15,.025),(0,.025)],
              .05,blue,body('l_shape_tool'))
    else:
        peg=body('peg')
        cube('Pusher / grip',(-.06,0,0),(.12,.05,.05),blue,.0012,peg)
        cube('Pusher / nose',(.06,0,0),(.12,.05,.05),ivory,.0012,peg)
        x,y,_=series[0]['goal_region'][:3]
        for j in range(5):
            cylinder('Target '+str(j),(x,y,.00006+j*.000055),.05-j*.010,.0001,
                     red if j%2==0 else white)


# Stage. Upper surface is exactly z=0. All decoration is visual only.
cube('Bench body',(-.12,0,-.058),(1.72,1.22,.094),carbon,.023)
cube('Light seam',(-.12,0,-.013),(1.708,1.206,.004),cyan,.0018)
cube('Table',(-.12,0,-.0056),(1.715,1.215,.0112),plate,.005)
cube('Floor',(0,0,-.57),(160,160,.02),dark,.002)
for side in [-1,1]:
    cube('Track Y '+str(side),(-.12,.555*side,.00008),(1.55,.006,.00014),rail,0)
    cube('Track X '+str(side),(-.12+.775*side,0,.00008),(.006,1.11,.00014),rail,0)
    for j in range(-7,8):
        cylinder('Seat %s.%s'%(side,j),(-.12+j*.1,.555*side,.0003),.007,.001,carbon,.00035)
        cylinder('Inlay %s.%s'%(side,j),(-.12+j*.1,.555*side,.0009),.004,.0002,titanium,0,n=6)
# Combine thin registration marks into one mesh to keep the GLB easy to navigate.
verts=[]; quads=[]
def mark(x,y,w,h):
    i=len(verts)
    verts.extend([(x+u*w/2,y+v*h/2,.000025) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    quads.append((i,i+1,i+2,i+3))
for x in range(-8,7):
    for y in range(-5,6):
        mark(x*.1,y*.1,.010,.0009)
        mark(x*.1,y*.1,.0009,.010)
for i in range(-70,71):
    for s in (-1,1):mark(i*.01-.12,s*.53,.0008,.012 if i%10==0 else .005)
mesh=bpy.data.meshes.new('Engraving')
mesh.from_pydata(verts,[],quads)
attach(bpy.data.objects.new('Grid',mesh),'Grid',stage,ink)
for i in range(4):
    cylinder('Base ring '+str(i),(-.615,0,-.001+i*.0004),(.126,.123,.116,.114)[i],
             .002,[rail,carbon,cyan,carbon][i],.0004)
for i in range(8):
    a=math.tau*i/8
    cylinder(f'Bolt {i}',(-.615+.102*math.cos(a),.102*math.sin(a),.0016),.0045,.002,
             titanium,.0004,n=6)


def aim(o,pt):
    o.rotation_euler=(Vector(pt)-o.location).to_track_quat('-Z','Y').to_euler()


def softbox(name,pt,power,x,y,color,target=(-.16,0,.15)):
    l=bpy.data.lights.new(name,'AREA')
    l.energy=power
    l.color=color
    l.shape='RECTANGLE'
    l.size=x
    l.size_y=y
    o=attach(bpy.data.objects.new(name,l),name,rig)
    o.location=pt
    aim(o,target)


softbox('Key',(.3,-1.3,1.9),73,1.65,1.12,(1,.90,.80))
softbox('Edge',(-1.0,1.0,1.45),100,.34,1.75,(.41,.74,1.))
softbox('Fill',(1.48,.65,.85),47,.4,1.0,(.58,.85,1.))
softbox('Hair',(-1.32,-.3,1.3),35,.5,.5,(.99,.64,.41))
softbox('Background',(0,2.7,.3),210,2,2,(.18,.56,.98),(0,2.3,-.56))


def camera(name,pt,end,target,f=50,ap=0):
    c=bpy.data.cameras.new(name)
    c.lens=f
    c.clip_start=.005
    c.clip_end=180
    o=attach(bpy.data.objects.new(name,c),name,rig)
    for frame,loc in [(0,pt),(ticks,end)]:
        o.location=loc
        aim(o,target)
        for k in ('rotation_euler','location'):o.keyframe_insert(k,frame=frame)
    if ap:
        focus=attach(bpy.data.objects.new(name+' • focus',None),name+' • focus',rig)
        focus.empty_display_size=.01
        focus.location=target
        c.dof.use_dof=True
        c.dof.focus_object=focus
        c.dof.aperture_fstop=ap
    return o


cam=camera('Hero',(1.32,-1.94,1.04),(.70,-2.16,.83),(-.20,0,.295),51,4.0)
camera('Bench',(.66,-1.06,1.12),(.92,-.82,.88),(-.075,.0,.10),51,6)
camera('Plan',(-.05,-.0001,1.75),(-.05,-.0001,1.55),(-.05,0,0),46)
if task=='peg':
    box=series[0]['box']
    _,y,z=d['spec']['hole']
    hole=Vector(box[:3])+Quaternion(box[3:]) @ Vector((-L,y,z))
    camera('Detail',hole+Vector((.45,-.46,.19)),hole+Vector((.38,-.27,.087)),
           hole+Vector((0,-.042,.016)),66,6.3)
else:
    x,y,z=series[0]['cube'][:3]
    target=(x+.037 if task=='poke' else .115,y,.044)
    camera('Detail',(.54,y-.59,.56),(.31,y-.63,.29),target,58,8)
part=series[0]['l_shape_tool' if task=='tool' else 'peg']
camera('Grip',Vector(part[:3])+Vector((.39,-.31,.26)),Vector(part[:3])+Vector((.29,-.40,.146)),
       Vector(part[:3])+Vector((-.025,-.03,.026)),63,6.3)
for i,e in enumerate(d['events']):
    sc.timeline_markers.new(str(i+1)+' · '+e['op'],frame=e['tick'])
for k,v in d['contact'].items():sc.timeline_markers.new(k,frame=v)
sc.camera=cam
sc.frame_set(next((e['tick'] for e in d['events'] if e['op']=='F'),ticks)-3)
opt.output.parent.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.save_as_mainfile(filepath=str(opt.output.resolve()),compress=True)
print('BUILT',sc.name,len(sc.objects),ticks,'ticks')
