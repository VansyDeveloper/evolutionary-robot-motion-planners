"""Static GLB for viewer.js. Actual world poses come from the trace selected in the UI."""
import argparse,sys,hashlib
from pathlib import Path
import bpy
p=argparse.ArgumentParser()
p.add_argument('--blend',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
source=a.blend.resolve()
before=hashlib.sha256(source.read_bytes()).digest()
assert source!=a.output.resolve() and a.output.suffix=='.glb'
bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False)
assert len([o for o in bpy.context.scene.objects if 'trace_key' in o])==13
a.output.parent.mkdir(exist_ok=True,parents=True)
rc=bpy.ops.export_scene.gltf(
    filepath=str(a.output.resolve()),export_format='GLB',export_extras=True,
    export_yup=True,export_animations=False,export_cameras=False,export_lights=False,
    export_draco_mesh_compression_enable=False)
assert rc=={'FINISHED'} and a.output.stat().st_size>100
assert hashlib.sha256(source.read_bytes()).digest()==before
print(a.output.name,hashlib.sha256(a.output.read_bytes()).hexdigest())

