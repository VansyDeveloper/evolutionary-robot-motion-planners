"""Lightweight tests without physics. Use only in-memory synthetic observations."""
import os
import unittest
from pathlib import Path
import experiment as e
from calibration import PRIOR,STEP,center

bank=Path(os.environ.get("BANK",e.BANK))
class Synthetic:
    def __init__(self):self.n=0
    def episode(self,p,seed):
        self.n+=1
        return dict(seed=seed,success=bool((p.z+seed)%3),progress=(p.y+25)/50,steps=len(p.ops),
                    notes=[[x,30,1,1] for x in p.ops])

class Study(unittest.TestCase):
    def test_splits(self):
        seen=set()
        for t in e.TASKS:
            test=e.splits(t,0)['test']
            self.assertTrue(seen.isdisjoint(test))
            seen.update(test)
            for i in range(e.N):
                ids=e.splits(t,i)
                self.assertEqual(ids['test'],test)
                self.assertEqual(sum(map(len,ids['train']))*8+len(ids['val'])*8,768)
                for x in ids['train']+[ids['val']]:
                    self.assertTrue(seen.isdisjoint(x))
                    seen.update(x)
        self.assertEqual(len(seen),3*(24*96+128))
        self.assertTrue(4000000<=min(seen)<=max(seen)<7000000)

    def test_bank_and_calibration(self):
        for t in e.TASKS:
            canonical=set()
            for i in range(e.N):
                groups=e.start(t,i,bank)
                self.assertEqual(len({tuple(z[0]) for z in groups.values()}),1)
                pop=groups['uniform'][0]
                canonical.add(center(t,pop[0],True))
                for g in range(7):
                    rows=[[Synthetic().episode(p,j) for j in range(8)] for p in pop]
                    kids,parents=e.calibrate(t,i,g,pop,rows)
                    elite=max(range(8),key=lambda j:e.fitness(rows[j]))
                    self.assertEqual(kids[0],pop[elite])
                    self.assertEqual(len(set(kids)),8)
                    self.assertEqual(len(parents),8)
                    self.assertTrue(all(isinstance(p,e.Program) for p in kids))
                    pop=kids
            self.assertEqual(len(canonical),1)

    def test_search_reconstruction(self):
        for t in e.TASKS:
            i=0
            parents=e.start(t,i,bank)
            w=Synthetic()
            cache={}
            stamp=e.tag(t,i,bank)
            records={}
            for g in range(8):
                item=e.generation(w,t,i,g,parents,cache,stamp)
                records[f'{t}-00-g{g}.json.gz']=item
                if g<7:parents=e.advance(t,i,g,item['methods'])
            history=e.replay_generations(records.__getitem__,t,i,bank)
            self.assertEqual(sum(r['physical'] for r in history),w.n)
            self.assertLess(w.n,768*4)
            self.assertEqual(set(e.comparators(e.best(history),history)),set(e.METHODS+e.DIAGNOSTICS))
            history[-1]['methods']['uniform']['winner']+=1
            with self.assertRaises(AssertionError):
                e.replay_generations(records.__getitem__,t,i,bank)

if __name__=='__main__':unittest.main()
