"""Bounded subprocess supervisor. Only terminates its own children."""
import time,os,subprocess as sp,sys,argparse
from pathlib import Path

def supervise():
    a=argparse.ArgumentParser()
    a.add_argument("script")
    a.add_argument("phase")
    a.add_argument("--workers",type=int,choices=range(1,7),default=1)
    a.add_argument("--reserve",type=int,default=0,help="stop if NVIDIA free memory falls below MiB")
    a.add_argument("--out",type=Path,default=Path("runs"))
    opt=a.parse_args()
    opt.out.mkdir(exist_ok=True,parents=True)
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    start=time.monotonic()
    active={}
    next_id=0
    try:
        while active or next_id<opt.workers:
            for proc,i in list(active.items()):
                if proc.poll() is None:continue
                del active[proc]
                if proc.returncode:
                    raise RuntimeError(f"Worker {i} exited {proc.returncode}. Inspect log.")
                print('done',i,round(time.monotonic()-start,1),flush=True)
            mb=1000000
            if opt.reserve:
                mb=int(sp.check_output(['nvidia-smi','--query-gpu=memory.free',
                         '--format=csv,noheader,nounits']).splitlines()[0])
                if mb<opt.reserve:raise RuntimeError('GPU reserve reached. Resume with identical command.')
            if next_id<opt.workers:
                if mb>=opt.reserve+550:
                    cmd=[sys.executable,'-u',opt.script,opt.phase,str(next_id),str(opt.workers),str(opt.out)]
                    print('start',next_id,mb,round(time.monotonic()-start,1),flush=True)
                    with (opt.out/f'{opt.phase}-{next_id}.log').open('a') as log:
                        active[sp.Popen(cmd,stdout=log,stderr=sp.STDOUT,env=env)]=next_id
                    next_id+=1
                elif not active:raise RuntimeError('Insufficient GPU headroom.')
            time.sleep(2)
    finally:
        for proc in active:
            if proc.poll() is None:proc.terminate()
        for proc in active:proc.wait(timeout=45)
    print("seconds",round(time.monotonic()-start,1),flush=True)
if __name__=="__main__":supervise()
