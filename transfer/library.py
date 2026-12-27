"""Extract robot skills from prior validation-selected programs without using a test outcome."""
from pathlib import Path
from dataclasses import dataclass,asdict
import hashlib,json,random,itertools
D=Path(__file__).resolve().parent
SOURCES=D.parent/'experiment'/'locked.json'
@dataclass(frozen=True)
class Skill:
    ops:str
    slow:int
    grasp:int=0
    servo:bool=True
    def __post_init__(self):
        assert self.ops in LEGAL and self.slow in (0,2,4)
        assert self.grasp in (-3,0,3) and type(self.servo)==bool
    def program(self):
        from policy import Program
        return Program(self.ops,slow=self.slow,grasp=self.grasp,servo=self.servo)
LEGAL=['ASC'+way+'P'+'W'*w+'F' for way in ('','A','H','AH') for w in range(3)]
def extract():
    src=SOURCES.read_bytes()
    assert hashlib.sha256(src).hexdigest()=='596de23a0c45c9575d90582954ba90c264930794b3d1136a470dd9fe9aaeb790'
    records=json.loads(src)
    bank={}
    for task in ('peg','tool'):
        for i in range(24):
            trial=f'{task}-{i:02}'
            choice=records[trial]['chosen']['calibrated']
            p=choice['program']
            assert choice['val'][0]>0
            # Portable signature: order, waits and relative movement timing.
            # Plug geometry, absolute motion times and new feedback are shared by all arms.
            k=Skill(p['ops'],p['slow'])
            if k not in bank:bank[k]=dict(skill=asdict(k),example=trial,source_validation=choice['val'][0],count=0)
            bank[k]['count']+=1
    assert len(bank)==3 and sum(x['count'] for x in bank.values())==48
    return list(bank.values())
def load():
    saved=json.loads((D/'skills.json').read_bytes())
    return [Skill(**r['skill']) for r in saved]
def start(source,block):
    if source=='library':return load()
    rng=random.Random(913700+block)
    if source=='cold':
        ops=rng.sample(LEGAL,3)
    elif source=='span':
        # One short approach, one full transfer and one intermediate route.
        ops=[rng.choice(LEGAL[:3]),rng.choice(LEGAL[9:]),rng.choice(LEGAL[3:9])]
        rng.shuffle(ops)
    else:raise ValueError(source)
    return [Skill(a,rng.choice([0,2])) for a in ops]
def edit(parent,block,generation):
    from dataclasses import replace
    rng=random.Random(914800+block*100+generation)
    alternatives=[x for x in LEGAL if x!=parent.ops]
    route=replace(parent,ops=rng.choice(alternatives))
    local=[replace(parent,slow=n) for n in (0,2,4) if n!=parent.slow]
    local+=[replace(parent,grasp=n) for n in (-3,0,3) if n!=parent.grasp]
    return [parent,route,rng.choice(local)]
if __name__=='__main__':
    print(json.dumps(extract(),indent=2))

