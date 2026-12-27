"""Build the distribution's camera streams, or export the web meshes, from the project root."""
from pathlib import Path
import os,subprocess as sp,sys,shutil,json
import cv2 as cv
base=Path(__file__).resolve().parents[1]
os.chdir(base)
work=Path('work')
out=work/'streams'
out.mkdir(parents=True,exist_ok=True)
(work/'check').mkdir(exist_ok=True)
build='--rebuild' in sys.argv
web='--models' in sys.argv
folder=Path('film')
if build:
    folder=work/'scenes'
    folder.mkdir(exist_ok=True)
    shutil.copytree('film/raw',folder/'raw',dirs_exist_ok=True)
def blender(name,*args):
    script='film/render.py' if name=='render' else f'study/cinema/{name}.py'
    sp.run([os.environ.get('BLENDER_BIN','blender'),'-b','--factory-startup','--disable-autoexec','-t','2',
            '--python-exit-code','1','-P',script,'--',*map(str,args)],check=True)
for p in sorted(Path('film').glob('*.blend')):
    f=folder/p.name
    task=f.stem.split('-')[0]
    if web and 'uniform' in p.stem: continue
    if build:
        blender('build','--trace',folder/'raw'/(f.stem+'.json'),'--meshes',os.environ['PANDA_MESHES'],'--output',f)
    blender('validate','--blend',f,'--raw',folder/'raw','--output',out/(f.stem+'-transforms.json'))
    if web:
        Path('lab/models').mkdir(exist_ok=True)
        blender('export','--blend',f,'--output',Path('lab/models')/(task+'.glb'))
        continue
    def render(*options):blender('render','--blend',f,'--out',out,*options)
    render('--width',1920,'--samples',24)
    if 'calibrated' in f.stem:
        render('--second-unit','--width',1536,'--samples',9 if task=='tool' else 10)
        if task=='tool':render('--tracking','--width',1536,'--samples',12)
if not web:
    for f in out.glob('*.mp4'):
        if '.work.' in f.name:continue
        cap=cv.VideoCapture(str(f))
        meta=json.loads(f.with_suffix('.json').read_bytes())
        assert cap.isOpened() and abs(cap.get(cv.CAP_PROP_FPS)-20)<.01
        for i in range(meta['first'],meta['last']+1):
            ok,frame=cap.read()
            if not ok or frame[::13,::13].mean()<10:raise RuntimeError(f'Check {f}, frame {i}')
        cap.release()
