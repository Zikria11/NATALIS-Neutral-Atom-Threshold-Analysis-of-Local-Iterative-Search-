"""Offline explicit local threshold decision proofs, not native wall-time traces."""
import hashlib,json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v14'))
from check import audit,advance,cost,empty,f,floors,future_scores,total
FORMAT='BSIDS-local-proof-v1'
def model(z):
 return {k:z[k] for k in ('stage','table','ids','cost')}
def digest(m):
 return hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def safe(m,v):
 return 21*v>=20*m['cost']
def minima(m,d):
 t=m['table']
 r=[[(t[j][i],*floors(t[j][i])) for i in row] for j,row in enumerate(d)]
 return ([min(o[0] for o,a,b in row) for row in r],
         max(min(a for o,a,b in row) for row in r),
         max(min(b for o,a,b in row) for row in r))
def cut(m,h,a,b):
 v=total(empty,h); a=f(math.sqrt(a));b=f(math.sqrt(b))
 return safe(m,f(f(v+a)+b)) and safe(m,f(f(v+b)+a))
def valid_model(m):
 assert set(m)=={'stage','table','ids','cost'}
 audit(dict(m,status='open',witness=[]))
def produce(z,max_nodes=200000,max_checks=2000000):
 m=model(z);valid_model(m)
 p={'format':FORMAT,'model_sha256':digest(m),'status':z['status']}
 if z['status']=='refuted':
  p['witness']=z['witness'];verify(m,p);return m,p
 assert z['status']=='certified'
 t=m['table'];n=len(t);d=[list(range(len(row))) for row in t]
 rounds=[];p['rounds']=rounds;nodes=0;checks=0
 def pay(k=1):
  nonlocal checks
  checks+=k
  if checks>max_checks:raise RuntimeError('proof work limit')
 while True:
  h,a,b=minima(m,d)
  if cut(m,h,a,b):p['terminal']=['root'];return m,p
  removed=[]
  for j,row in enumerate(d):
   drop=[]
   for i in row:
    pay();o=t[j][i];x,y=floors(o)
    if cut(m,h[:j]+[o[0]]+h[j+1:],max(a,x),max(b,y)):drop.append(i)
   removed.append(drop)
  if not any(removed):break
  rounds.append(removed)
  d=[[i for i in row if i not in gone] for row,gone in zip(d,map(set,removed))]
  if any(not row for row in d):p['terminal']=['empty'];return m,p
 def tree(j,s):
  nonlocal nodes
  nodes+=1
  if nodes>max_nodes:raise RuntimeError('proof size limit')
  if safe(m,total(s,h[j:])):return ['bound']
  if j==n:raise AssertionError('cheaper feasible path')
  if j==1 and s[1] and n>=3:
   for k in range(j+1,n):
    pay(len(d[k]))
    if all(safe(m,v) for v in future_scores(s,j,k,[t[k][i] for i in d[k]],h)):
     return ['future',k]
  children=[]
  for i in d[j]:
   pay();q=advance(s,t[j][i])
   if q is not None:children.append([i,tree(j+1,q)])
  return ['split',children]
 p['terminal']=tree(0,empty)
 return m,p

def verify(m,p):
 """Check every recorded inference. Never search for a missing proof."""
 if not __debug__:raise RuntimeError('do not run with -O')
 valid_model(m);assert p['format']==FORMAT and p['model_sha256']==digest(m)
 if p['status']=='refuted':
  assert set(p)=={'format','model_sha256','status','witness'}
  assert not safe(m,cost(m['table'],p['witness']))
  return {'refutation':1}
 assert p['status']=='certified' and set(p)=={'format','model_sha256','status','rounds','terminal'}
 from collections import Counter
 counts=Counter()
 t=m['table'];n=len(t);d=[list(range(len(row))) for row in t]
 for r in p['rounds']:
  assert len(r)==n and all(d) and any(r)
  h,a,b=minima(m,d)
  for j,drop in enumerate(r):
   assert all(type(i)==int and i in d[j] for i in drop)
   assert len(set(drop))==len(drop)
   for i in drop:
    o=t[j][i];x,y=floors(o)
    assert cut(m,h[:j]+[o[0]]+h[j+1:],max(a,x),max(b,y))
    counts['eliminations']+=1
  d=[[i for i in row if i not in gone] for row,gone in zip(d,map(set,r))]
  counts['rounds']+=1
 term=p['terminal']
 if term==['empty']:
  assert any(not row for row in d);counts['empty']+=1;return dict(counts)
 assert all(d);h,a,b=minima(m,d)
 if term==['root']:
  assert cut(m,h,a,b);counts['root']+=1;return dict(counts)
 def check_tree(node,j,s):
  assert isinstance(node,list) and node
  kind=node[0];counts[kind]+=1
  if kind=='bound':
   assert node==['bound'] and safe(m,total(s,h[j:]));return
  if kind=='future':
   assert len(node)==2 and type(node[1])==int and j==1 and s[1] and j+1<=node[1]<n
   k=node[1]
   assert all(safe(m,v) for v in future_scores(s,j,k,[t[k][i] for i in d[k]],h));return
  assert kind=='split' and len(node)==2 and j<n
  feasible=[]
  for i in d[j]:
   q=advance(s,t[j][i])
   if q is not None:feasible.append((i,q))
  children=node[1]
  assert isinstance(children,list) and len(children)==len(feasible)
  for child,(i,q) in zip(children,feasible):
   assert isinstance(child,list) and len(child)==2 and type(child[0])==int and child[0]==i
   check_tree(child[1],j+1,q)
 check_tree(term,0,empty);return dict(counts)
if __name__=='__main__':
 if len(sys.argv)!=3:raise SystemExit('usage: proof.py model.json proof.json')
 print(json.dumps(verify(*[json.loads(Path(x).read_text()) for x in sys.argv[1:]]),sort_keys=True))
