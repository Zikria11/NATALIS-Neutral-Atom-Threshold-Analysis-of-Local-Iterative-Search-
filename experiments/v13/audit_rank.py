"""Exhaustive independent bound stress test; generate stage tables with known optimum."""
import json,math,random
from collections import Counter
from pathlib import Path
from check import empty,advance,total,f,floors,cost
root=Path(__file__).resolve().parents[2];out=root/'results/v13';rng=random.Random(1612202712)
counts=Counter();cases=[]
vals=[0.,2**-149,2**-126,0.25,1.,4.,16.,1e-6,1e6,2**25,2**50]
def val():return f(rng.choice(vals) if rng.random()<.3 else rng.random()*100)
def gen():
 stage=rng.choice(['gate','storage']);rows=[]
 for j in range(rng.randint(1,5)):
  row=[];src=rng.sample([(i,k) for i in range(5) for k in range(5)],2)
  for k in range(rng.randint(2,5)):
   m=2 if stage=='gate' else rng.randint(0,1)
   dest=rng.sample([(i,k) for i in range(5) for k in range(5)],m)
   row.append([val()]+[[*src[i],*dest[i],val()] for i in range(m)])
  rows.append(row)
 return stage,rows
# Include a simple deliberately conflicting gate pair to exercise a second-rank floor.
inputs=[('gate',[[[0.,[0,0,0,1,1.],[0,1,0,2,1.]]],[[0.,[1,0,1,2,4.],[1,1,1,1,4.]]]])]+[gen() for _ in range(500)]
for stage,rows in inputs:
 h=[min(o[0] for o in row) for row in rows]
 a=max(min(floors(o)[0] for o in row) for row in rows)
 b=max(min(floors(o)[1] for o in row) for row in rows)
 leaves=[]
 def walk(j,p,path):
  if j==len(rows):
   v=total(p);leaves.append((v,path));return v
  vals=[]
  for k,o in enumerate(rows[j]):
   q=advance(p,o)
   if q is not None:
    v=walk(j+1,q,path+[k])
    if v is not None:vals.append(v)
  if not vals:return None
  exact=min(vals);old=total(p,h[j:]);ds=sorted((d for _,d in p[1]),reverse=True)+[0.,0.]
  L=total((p[0],[],p[2]),h[j:]);x=f(math.sqrt(max(a,ds[0])));y=f(math.sqrt(max(b,ds[1])))
  rank=min(f(f(L+x)+y),f(f(L+y)+x));combined=max(old,rank)
  assert old<=combined<=exact,(old,rank,exact,rows,path)
  counts['prefixes']+=1;counts['strengthened']+=rank>old
  return exact
 opt=walk(0,empty,[])
 if opt is None:counts['infeasible_tables']+=1;continue
 counts['feasible_tables']+=1;counts['leaves']+=len(leaves)
 u,ids=rng.choice(leaves);assert u==cost(rows,ids)
 cases.append(dict(seq=len(cases)+1,stage=stage,table=rows,ids=ids,cost=u,opt=opt,expected='certified' if 21*opt>=20*u else 'refuted',status='open',witness=[]))
with (out/'tiny.jsonl').open('x') as f1:
 for c in cases:f1.write(json.dumps(c)+'\n')
print(dict(counts),flush=True)
