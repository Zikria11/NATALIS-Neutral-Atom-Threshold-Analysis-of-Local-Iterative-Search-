import random
import unittest
from fractions import Fraction
from src.certified_tree import Node, ids_certificate

def tree(rng, depth):
    if depth == 0 or rng.random() < .12:
        c = rng.randrange(0, 100)
        return Node(rng.randrange(150), rng.randrange(c+1), cost=c), c
    branches = [tree(rng, depth-1) for _ in range(rng.randrange(2,5))]
    optimum = min(c for _,c in branches)
    return Node(rng.randrange(150), rng.randrange(optimum+1), tuple(n for n,_ in branches)), optimum

class CertificateTests(unittest.TestCase):
    def test_evicted_optimum(self):
        root = Node(0,0,(Node(0,100,cost=100), Node(10,50,cost=50),Node(20,1,cost=1)))
        u,l,ok,*_ = ids_certificate(root,0,1)
        self.assertEqual((u,l,ok),(100,1,False))
    def test_exact_zero(self):
        root = Node(0,0,cost=0)
        self.assertEqual(ids_certificate(root,0,1)[:3],(0,0,True))
    def test_random_tree_invariants(self):
        rng = random.Random(862)
        count = certified = 0
        for _ in range(300):
            root,opt = tree(rng,4)
            for cap in (0,1,5,20):
                for trials in (1,3,10):
                    eps = Fraction(1,20)
                    u,l,ok,_,peak = ids_certificate(root,cap,trials,eps)
                    self.assertLessEqual(l,opt)
                    self.assertLessEqual(opt,u)
                    self.assertLessEqual(peak,cap+trials)
                    if ok:
                        self.assertLessEqual(u,(1+eps)*opt)
                        certified += 1
                    count += 1
        print(f"synthetic runs={count}; certified={certified}; invariant violations=0")
if __name__ == "__main__":
    unittest.main()
