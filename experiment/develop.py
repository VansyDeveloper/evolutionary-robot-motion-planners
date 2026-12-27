"""Development only. Disjoint seeds. ManiSkill simulation, no policy access to ground truth."""
import sys,time
from pathlib import Path
from itertools import product
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"study"))
from design import Program,save,read,normalized,fitness

def grid(t,phase):
    if phase=='grid':
        if t=='peg':
            return [Program("ASC"+path+"F",y,z,grasp) for path,y,z,grasp in
                     product(("P","PW","HP","AHP"),(0,1),(2,3,4,5),(-8,0,8))]
        return [Program("ASCAHPF",y,z,grasp,lift,slow) for y,z,grasp,lift,slow in
                product((-10,-3,3),(-4,1,6),(0,8),(0,20),(-1,0))]
    if phase=='timing':
        if t=='peg':
            return [Program("ASC"+path+"F",1,4,grasp,slow=s) for path,grasp,s in
                     product(("P","PW","PWW","HP","HPW","AP","PP","WP"),(0,10,20),(-1,0,2,4))]
        return [Program("ASC"+route+"PF",y,2,grasp,lift,slow) for route,y,grasp,lift,slow in
                product(("H","AH"),(-10,0),(0,10,20),(-18,10,36),(-2,0))]
    if phase=='check':
        if t=='peg':
            return [Program("ASC"+path+"F",1,z,grasp,slow=s) for path,z,grasp,s in
                    product(("PW","HP"),(3,4),(4,10),(0,2))]+[
                    Program("ASCPFW",-1,0), Program("ASCPWWF",1,4,8),
                    Program("ASCPWF",0,4,8),Program("ASCPWF",1,4,12,slow=3),
                    Program("ASCPWF",1,4,8,slow=4),Program("ASCPWF",1,4,4,slow=4),
                    Program("ASCPWF",1,4,8,slow=1),Program("ASCHPWF",1,4,8)]
        return [Program("ASCAHPF",-3,1,g,h,s) for g,h,s in
                product((8,12,16,20),(0,20),(-1,0))]+[Program("ASCAHPF",-3,0),
                Program("ASCHPF",-3,1,8,20),Program("ASCAHPF",0,0,10,20),
                Program("ASCAHPF",-10,2,12,20,-1),Program("ASCAHPF",-10,2,16,20,-1),
                Program("ASCAHPF",-3,1,12,10,-2),Program("ASCAHPF",-3,1,16,24,-2),
                Program("ASCAHPF",-3,1,18,30,-1)]
    raise ValueError(phase)

def main(phase,idx,num,root):
    from world import World
    for t in ('peg','tool'):
        arms=grid(t,phase)
        w=World(t)
        try:
            base=dict(grid=7000000,timing=7200000,check=7400000)[phase]+(100000 if t=='tool' else 0)
            for k in range(idx,len(arms),num):
                p=arms[k]
                path=root/f'{phase}-{t}-{k:03}.json.gz'
                if path.exists():
                    assert read(path)['p']==p.json()
                    continue
                start=time.monotonic()
                rows=[normalized(w.episode(p,seed)) for seed in range(base,base+(128 if phase=="check" else 32))]
                wall=time.monotonic()-start
                save(path,dict(task=t,p=p.json(),rows=rows,wall=wall))
                print(t,k,fitness(rows),list(p.json().values()),round(wall,2),flush=True)
        finally:w.close()

if __name__=='__main__':main(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),Path(sys.argv[4]))
