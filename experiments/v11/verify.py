"""Independent replay of newly decisive claims; previous V9 study claims were checked on identical tables."""
from pathlib import Path
import csv,json,sys
from collections import defaultdict,Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v10'))
from check import audit, cost, f, floors, empty, advance, total
import math
root=Path(__file__).resolve().parents[2];old=root/'results/v9study';out=root/'results/v11'
def claims(p):
 d=defaultdict(list)
 for line in p.open():
  z=json.loads(line);d[Path(z['file']).name,int(z['seq'])].append(z)
 return d
previous=claims(old/'claims.jsonl');now=claims(out/'claims.jsonl')
observed=defaultdict(set);n=0
for r in csv.DictReader((out/'run.csv').open()):
 n+=1
 if r['status']!='open':observed[Path(r['file']).name,int(r['seq'])].add(r['status'])
assert n==5507*9 and set(observed)==set(now)
for k,ss in observed.items():
 assert len(ss)==1 and ss=={x['status'] for x in now[k]}
 if k in previous:assert ss=={x['status'] for x in previous[k]}
def matching(graph, forced=None):
 # Independently force a single edge, then find a complete matching for remaining slots.
 used={};omit=-1
 if forced:
  omit,dest=forced;used[dest]=omit
 def dfs(i,seen):
  for d in graph[i]:
   if d in seen:continue
   seen.add(d)
   if d not in used or (used[d]!=omit and dfs(used[d],seen)):
    used[d]=i;return True
  return False
 for i in sorted(range(len(graph)),key=lambda k:len(graph[k])):
  if i!=omit and not dfs(i,set()):return None
 return {i:d for d,i in used.items()}
def hall_filter(dom):
 graph=[];positions={}
 def key(o,j,k):
  return tuple(o[k+1][2:4]) if len(o)>k+1 else ('dummy',j,k)
 for j,row in enumerate(dom):
  slots=max(1,max(len(o)-1 for o,*_ in row));positions[j]=list(range(len(graph),len(graph)+slots))
  for k in range(slots):graph.append({key(o,j,k) for o,*_ in row})
 match=matching(graph)
 if match is None:return None
 taken=set(match.values());supports=[]
 for i,row in enumerate(graph):
  supports.append({d for d in row if d==match[i] or d not in taken or matching(graph,(i,d)) is not None})
 result=[]
 for j,row in enumerate(dom):
  left=[o for o in row if all(key(o[0],j,k) in supports[i] for k,i in enumerate(positions[j]))]
  if not left:return None
  result.append(left)
 return result
def replay(z,claim):
 audit(dict(z,status='open',witness=[]));table=z['table'];u=z['cost']
 def safe(v):return 21*v>=20*u
 if claim['status']=='refuted':
  v=cost(table,claim['witness']);assert not safe(v);return
 assert claim['status']=='certified'
 dom=[[(o,*floors(o)) for o in row] for row in table]
 def cut(h,a,b):
  v=total(empty,h);a=f(math.sqrt(a));b=f(math.sqrt(b));return safe(f(f(v+a)+b)) and safe(f(f(v+b)+a))
 while True:
  h=[min(o[0] for o,x,y in row) for row in dom]
  a=max(min(x for o,x,y in row) for row in dom)
  b=max(min(y for o,x,y in row) for row in dom)
  if cut(h,a,b):return
  assert len(dom)<=20
  nxt=[]
  for j,row in enumerate(dom):
   left=[(o,x,y) for o,x,y in row if not cut(h[:j]+[o[0]]+h[j+1:],max(a,x),max(b,y))]
   if not left:return
   nxt.append(left)
  nxt=hall_filter(nxt)
  if nxt is None:return
  if all(len(x)==len(y) for x,y in zip(nxt,dom)):break
  dom=nxt
 assert len(dom)<=16
 def cover(j,p):
  if safe(total(p,h[j:])):return
  assert j<len(dom),'cheaper feasible path found'
  for o,_,_ in dom[j]:
   q=advance(p,o)
   if q is not None:cover(j+1,q)
 cover(0,empty)
pending={k:v for k,v in now.items() if k not in previous};print('Previously checked distinct stages',len(now)-len(pending),'new decisive stages',len(pending),flush=True)
cnt=Counter()
for p in sorted(old.glob('*_export.csv.jsonl')):
 for line in p.open():
  z=json.loads(line);k=p.name,z['seq']
  if k not in pending:continue
  for claim in pending.pop(k):
   replay(z,claim);cnt[claim['status']]+=1
  print(p.name,z['seq'],dict(cnt),flush=True)
assert not pending
print('PASS',n,dict(cnt))
