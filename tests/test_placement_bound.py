import random
import unittest
from math import inf
from src.placement_bound import Option, extend, bound

def verify(groups, h, jobs, used, counts):
    b = bound(groups,h,jobs,used)
    counts[0] += 1
    if not jobs:
        opt = sum(m for _,_,m in groups)+h
    else:
        opts=[verify(extend(groups,o),h+o.lookahead,jobs[1:],used.union(o.targets),counts)
              for o in jobs[0] if used.isdisjoint(o.targets)]
        opt=min(opts,default=inf)
    if not b <= opt:
        raise AssertionError((b,opt,groups,jobs,used))
    if opt != inf:
        counts[1]+=1
        if b == opt: counts[2]+=1
    return opt

class BoundTests(unittest.TestCase):
    def test_exhaustive_random_toy_placements(self):
        rng=random.Random(20261215)
        counts=[0,0,0]
        for _ in range(400):
            sites=[(i,j) for i in range(3) for j in range(3)]
            jobs=[]
            for _ in range(rng.randint(2,4)):
                k=rng.choice((1,2))
                starts=rng.sample(sites,k)
                opts=[]
                for _ in range(rng.randint(2,5)):
                    targets=rng.sample(sites,k)
                    moves=tuple((a,b,abs(a[0]-b[0])+abs(a[1]-b[1])) for a,b in zip(starts,targets))
                    opts.append(Option(tuple(targets),moves,rng.randrange(4)))
                jobs.append(opts)
            verify([],0,jobs,set(),counts)
        print(f"toy placement nodes={counts[0]}; feasible nodes={counts[1]}; tight bounds={counts[2]}; violations=0")
