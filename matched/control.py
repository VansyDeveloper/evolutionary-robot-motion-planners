"""Conservative launcher for a shared machine. Only manages its own workers."""
import os,sys,time,subprocess as sp,signal
from pathlib import Path
from datetime import datetime,timezone
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
def launch():
    phase=sys.argv[1]
    assert phase in ('train','test','reverse')
    count=int(sys.argv[2]) if len(sys.argv)>2 else 4
    assert 1<=count<=4
    out=Path(sys.argv[3] if len(sys.argv)>3 else 'runs')
    out.mkdir(parents=True,exist_ok=True)
    active={};slot=0;held=set()
    try:
        while active or slot<count:
            for p,i in list(active.items()):
                if p.poll() is None:continue
                del active[p]
                held.discard(p)
                if p.returncode:raise RuntimeError(f'{phase} worker {i}, exit {p.returncode}')
                print('complete',i,flush=True)
            free=int(sp.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits']).splitlines()[0])
            load=os.getloadavg()[0]
            if free<4500:raise RuntimeError('GPU memory reserve reached')
            capacity=1 if load>33 else 2 if load>29 else 4
            for pos,p in enumerate(active):
                if pos>=capacity and p not in held:
                    p.send_signal(signal.SIGSTOP);held.add(p)
                if pos<capacity and p in held:
                    p.send_signal(signal.SIGCONT);held.remove(p)
            if slot<count and slot<capacity and free>5200:
                f=out/f'{phase}-{slot}.log'
                with f.open('a') as log:
                    cmd=[sys.executable,'-Bu',str(Path(__file__).with_name('run_series.py')),phase,str(slot),str(count),str(out)]
                    p=sp.Popen(cmd,stdout=log,stderr=sp.STDOUT)
                active[p]=slot
                print(datetime.now(timezone.utc).isoformat(),phase,slot,p.pid,free,load,flush=True)
                slot+=1
            time.sleep(3 if slot<count else 10)
    finally:
        for p in held:
            if p.poll() is None:p.send_signal(signal.SIGCONT)
        for p in active:
            if p.poll() is None:p.terminate()
        for p in active:p.wait(timeout=45)
    print('FINISHED',phase,datetime.now(timezone.utc).isoformat(),flush=True)
if __name__=='__main__':launch()
