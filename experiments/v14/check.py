"""Independent binary32 verifier. Requires Python 3.10+, no compiler imports."""
import csv,json,math,struct,sys,time,itertools
from pathlib import Path
from collections import Counter
if not __debug__:raise RuntimeError('run without -O')
fp=struct.Struct('f')
def f(x):return fp.unpack(fp.pack(x))[0]
def order(x,y):return (x>y)-(x<y)
def fits(a,b):
 return all(order(a[i],b[i])==order(a[i+2],b[i+2]) for i in (0,1))
def advance(state,o):
 used,groups,look=state
 dest=frozenset((m[2],m[3]) for m in o[1:])
 if used & dest:return None
 groups=list(groups)
 for m in o[1:]:
  for i,(members,d) in enumerate(groups):
   if all(fits(m,b) for b in members):
    groups[i]=(members+(m,),max(m[4],d));break
  else:groups.append(((m,),m[4]))
 return used|dest,groups,f(look+o[0])
def total(state,rest=()):
 v=state[2]
 for h in rest:v=f(v+h)
 for _,dist in state[1]:v=f(v+f(math.sqrt(dist)))
 return v
empty=(frozenset(),[],0.)
def cost(table,path):
 assert len(path)==len(table)
 p=empty
 for row,i in zip(table,path):
  assert type(i)==int and 0<=i<len(row)
  p=advance(p,row[i]);assert p is not None
 return total(p)
def floors(o):
 ds=sorted((m[4] for m in o[1:]),reverse=True)
 return (ds[0] if ds else 0.,ds[1] if len(ds)==2 and not fits(o[1],o[2]) else 0.)
def relaxed_scores(p,o,look):
 used,groups,_=p
 moves=o[1:]
 if any(tuple(m[2:4]) in used for m in moves):return
 # Enumerate every possible assignment of these movements into prefix or two new groups.
 # Existing groups retain their order; new groups follow in either order.
 count=len(groups)
 allowed=[[i for i,(members,_) in enumerate(groups) if all(fits(m,b) for b in members)]+[count,count+1] for m in moves]
 for placement in itertools.product(*allowed):
  if len(moves)==2 and placement[0]==placement[1] and not fits(moves[0],moves[1]):continue
  distances=[d for _,d in groups]+[0.,0.]
  for m,g in zip(moves,placement):distances[g]=max(distances[g],m[4])
  v=look
  for d in distances:v=f(v+f(math.sqrt(d)))
  yield v
def future_scores(p,j,k,domain,h):
 for o in domain:
  look=p[2]
  for i in range(j,len(h)):look=f(look+(o[0] if i==k else h[i]))
  yield from relaxed_scores(p,o,look)
def audit(z):
 rows=z['table'];n=len(rows)
 assert z['stage'] in ('storage','gate') and n>0
 for row in rows:
  assert row
  for o in row:
   assert (len(o)==3 if z['stage']=='gate' else len(o) in (1,2))
   assert o[0]>=0 and math.isfinite(o[0]) and f(o[0])==o[0]
   assert len({tuple(m[2:4]) for m in o[1:]})==len(o)-1
   for m in o[1:]:
    assert len(m)==5 and all(type(x)==int and 0<=x<256 for x in m[:4])
    assert m[4]>=0 and math.isfinite(m[4]) and f(m[4])==m[4]
 u=cost(rows,z['ids']);assert u==z['cost']
 def safe(v):return 21*v>=20*u
 if z['status']=='refuted':
  v=cost(rows,z['witness']);assert not safe(v)
  return v
 assert not z['witness']
 if z['status']=='open':return None
 assert z['status']=='certified'
 # Simultaneous elimination to a fixed point, independent of producer order.
 dom=[[(o,*floors(o)) for o in row] for row in rows]
 def cut(h,a,b):
  v=total(empty,h);a=f(math.sqrt(a));b=f(math.sqrt(b))
  return safe(f(f(v+a)+b)) and safe(f(f(v+b)+a))
 while True:
  h=[min(o[0] for o,x,y in row) for row in dom]
  a=max(min(x for o,x,y in row) for row in dom)
  b=max(min(y for o,x,y in row) for row in dom)
  if cut(h,a,b):return None
  assert n<=16
  nxt=[]
  for j,row in enumerate(dom):
   left=[(o,x,y) for o,x,y in row if not cut(h[:j]+[o[0]]+h[j+1:],max(a,x),max(b,y))]
   if not left:return None
   nxt.append(left)
  if all(len(x)==len(y) for x,y in zip(nxt,dom)):break
  dom=nxt
 # Independent full branch coverage using first-compatible group construction.
 def cover(j,p):
  if safe(total(p,h[j:])):return
  if j==n:raise AssertionError('cheaper feasible path found')
  if j==1 and p[1] and n>=3:
   # Test all non-next future jobs, independent of the producer's selected job.
   for k in range(j+1,n):
    if all(safe(v) for v in future_scores(p,j,k,[o for o,_,_ in dom[k]],h)):return
  for o,_,_ in dom[j]:
   q=advance(p,o)
   if q is not None:cover(j+1,q)
 cover(0,empty)
def check(path):
 path=Path(path)
 companion=path.with_suffix('') if path.name.endswith('.csv.jsonl') else path.with_suffix('.csv')
 with companion.open() as inp:rows=list(csv.DictReader(inp))
 assert rows and [int(x['seq']) for x in rows]==list(range(1,len(rows)+1))
 pending={i for i,x in enumerate(rows,1) if x['status']!='open'}
 seen=set();counts=Counter()
 with path.open() as inp:
  for line in inp:
   z=json.loads(line);i=z['seq'];assert i not in seen and 1<=i<=len(rows)
   seen.add(i);x=rows[i-1]
   assert x['stage']==z['stage'] and x['status']==z['status'] and int(x['jobs'])==len(z['table'])
   assert f(float(x['ids_cost']))==z['cost']
   v=audit(z)
   if v is not None:assert f(float(x['alternative']))==v
   counts[z['status']]+=1
 assert pending<=seen
 print(path.name,dict(counts),flush=True)
if __name__=='__main__':
 if not sys.argv[1:]:raise SystemExit('supply one or more evidence .jsonl paths')
 for arg in sys.argv[1:]:check(arg)
