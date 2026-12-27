import unittest
from methods import *
class Methods(unittest.TestCase):
    def test_split(self):
        used=set()
        for t in TASKS:
            tr=[]
            for i in range(N):
                a,b=seeds(t,i)
                tr.extend(sum(a,[])+b)
            allseeds=tr+test_seeds(t)
            self.assertEqual(len(set(allseeds)),len(allseeds))
            self.assertFalse(used.intersection(allseeds))
            used.update(allseeds)
        self.assertGreater(min(used),9000000)

    def test_directions(self):
        for i in range(N):
            for g in range(7):
                p=vectors('pairs',i,g);a=vectors('angles',i,g)
                for b in [p,a,vectors('random',i,g)]:self.assertEqual(len(set(b)),6)
                for k in range(0,6,2):
                    self.assertEqual(p[k],a[k])
                    for b,dp in [(p,-2),(a,0)]:
                        self.assertEqual(sum(x*y for x,y in zip(b[k],b[k+1])),dp)
    def test_roles(self):
        for t in TASKS:
            for i in range(N):
                pseudo=random.Random(i)
                for m in NAMES:
                    ps,_=start(t,i)
                    for g in range(7):
                        rows=[[dict(success=pseudo.randrange(2),progress=0,steps=99,
                            notes=[('A',75,0.,0.),('S',70,0.,0.),('C',24,0.,0.),('P',33,1.,1.)])] for _ in ps]
                        ps,tag=advance(m,t,i,g,ps,rows)
                        self.assertEqual((len(ps),len(set(ps)),len(tag)),(8,8,8))
                        if not g and m in ('calibrated','warm','random','pairs','angles'):
                            self.assertEqual(ps[1],center(t,Program('ASCPF'),True))
    def test_rule(self):
        seq=[(c,25,0,0) for c in 'ASCPF']
        self.assertEqual(evolution.diagnose(seq),'carry')
        self.assertEqual(relax(seq),'contact')
if __name__=='__main__':unittest.main()
