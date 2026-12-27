"""Local llama.cpp binding over a private Unix socket. Only a finite grammar is accepted."""
import os,socket,http.client,time,subprocess as sp,json,hashlib,contextlib
from pathlib import Path
MODEL_SHA='509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c'
class Client(http.client.HTTPConnection):
    def __init__(self,path):
        super().__init__('localhost',timeout=360)
        self.path=str(path)
    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)
def request(path,obj=None):
    conn=Client(path)
    try:
        if obj is None:conn.request('GET','/health')
        else:conn.request('POST','/completion',json.dumps(obj),{'Content-Type':'application/json'})
        r=conn.getresponse()
        val=json.loads(r.read())
        if r.status!=200:raise RuntimeError((r.status,val))
        return val
    finally:conn.close()
def predict(path,prompt,options,seed):
    grammar='root ::= '+' | '.join(json.dumps(s) for s in options)+'\n'
    args=dict(prompt=prompt,grammar=grammar,seed=seed,n_predict=24,temperature=0.65,top_p=0.95,
              top_k=40,cache_prompt=False,stream=False)
    tic=time.perf_counter()
    out=request(path,args)
    text=out['content'].strip()
    result=dict(query=args,output=text,n_in=out['tokens_evaluated'],n_out=out['tokens_predicted'],
                elapsed=round(time.perf_counter()-tic,4))
    if text not in options:result['invalid']=True
    return result
@contextlib.contextmanager
def model(binary,weights,folder):
    folder=Path(folder).resolve()
    folder.mkdir(exist_ok=True,parents=True)
    sock=folder/('qwen'+str(os.getpid())+'.sock')
    with open(weights,'rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==MODEL_SHA
    available=int(sp.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits']).splitlines()[0])
    if available<13000:raise RuntimeError('Insufficient headroom for the optional model')
    with open(folder/'runtime.log','a') as log:
        cmd=[str(binary),'-m',str(weights),'--host',str(sock),'-c','2048','-np','1','-ngl','99','-t','1','-tb','1','--no-webui']
        p=sp.Popen(cmd,stdout=log,stderr=sp.STDOUT,env=dict(os.environ,OMP_NUM_THREADS='1'))
        try:
            for _ in range(150):
                if p.poll() is not None:raise RuntimeError('See runtime.log for engine error')
                try:
                    if request(sock).get('status')=='ok':break
                except (OSError,RuntimeError):pass
                time.sleep(1)
            else:raise TimeoutError('engine start')
            yield sock
        finally:
            if p.poll() is None:p.terminate()
            try:p.wait(20)
            except sp.TimeoutExpired:
                p.kill();p.wait()
if __name__=='__main__':
    import sys
    with model(sys.argv[1],sys.argv[2],'engine-check') as sock:
        print(predict(sock,'<|im_start|>user\nWrite a sequence ABC or DEF.<|im_end|>\n<|im_start|>assistant\n',['ABC','DEF'],3057))
