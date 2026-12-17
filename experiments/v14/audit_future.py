import json,math
from collections import Counter
from pathlib import Path
from check import empty,advance,total,f,future_scores
root=Path(__file__).resolve().parents[2];out=root/'results/v14'
counts=Counter()
for z in map(json.loads,(out/'tiny.jsonl').open()):
 rows=z['table'];n=len(rows);h=[min(o[0] for o in row) for row in rows]
 def rec(j,p):
  if j==n:return total(p)
  v=[]
  for o in rows[j]:
   q=advance(p,o)
   if q is not None:
    x=rec(j+1,q)
    if x is not None:v.append(x)
  if not v:return None
  exact=min(v)
  if j==1 and n>=3 and p[1]:
   counts['feasible_prefixes']+=1
   old=total(p,h[j:]);best=old
   for k in range(j+1,n):
    relax=min(future_scores(p,j,k,rows[k],h),default=math.inf)
    assert relax<=exact,(z['seq'],j,k,relax,exact)
    counts['job_bounds']+=1;best=max(best,relax)
   counts['strengthened']+=best>old
   assert best<=exact
  return exact
 optimum=rec(0,empty);assert optimum==z['opt'];counts['tables']+=1
print(dict(counts),flush=True)
