"""Exact local threshold decision using Z3 binary32 operations, without the C++ bounds."""
import json,math,struct,sys,time
from pathlib import Path
import z3 as z
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v10'))
from check import cost,audit
start=time.monotonic()
t=json.load(open(sys.argv[1]));u=t['cost'];table=t['table']
audit(dict(t,status='open',witness=[]))
def bits(x):return struct.unpack('<I',struct.pack('<f',x))[0]
def flt(b):return struct.unpack('<f',struct.pack('<I',b))[0]
def bv(v,w=32):return z.BitVecVal(v,w)
def fp(b):return z.fpBVToFP(b,z.Float32())
rne=z.RNE();zero=bv(0)
# Largest nonnegative float32 satisfying the strict threshold, computed via exact double arithmetic.
# Multiplication by 20 or 21 has at most 29 significant bits for a binary32 operand.
if u==0:
 print(json.dumps(dict(result='unsat',build_s=0,solve_s=0,zero_cost=True)));sys.exit(0)
lo=0;hi=bits(u)
while lo<hi:
 m=(lo+hi+1)//2
 if 21*flt(m)<20*u:lo=m
 else:hi=m-1
limit=lo
s=z.Solver();s.set(timeout=5000,random_seed=1612202691)
def choose(idx,values,w):
 def tree(a,b):
  if a+1==b:return bv(values[a],w)
  if all(values[i]==values[a] for i in range(a+1,b)):return bv(values[a],w)
  m=(a+b)//2
  return z.If(z.ULT(idx,bv(m,idx.size())),tree(a,m),tree(m,b))
 return tree(0,len(values))
sqrt_cache={}
def sqrtbits(d):
 b=bits(d)
 if b not in sqrt_cache:
  sqrt_cache[b]=z.simplify(z.fpToIEEEBV(z.fpSqrt(rne,fp(bv(b))))).as_long()
 return sqrt_cache[b]
idxs=[];moves=[];look=[]
for j,row in enumerate(table):
 w=max(1,len(row).bit_length());idx=z.BitVec('option_%d'%j,w);idxs.append(idx)
 s.add(z.ULT(idx,bv(len(row),w)))
 look.append(choose(idx,[bits(o[0]) for o in row],32))
 for k in range(max(len(o)-1 for o in row)):
  vals=[o[k+1] if len(o)>k+1 else [0,0,0,0,0.] for o in row]
  active=choose(idx,[int(len(o)>k+1) for o in row],1)==bv(1,1)
  coords=[choose(idx,[v[c] for v in vals],8) for c in range(4)]
  dist=choose(idx,[sqrtbits(v[4]) for v in vals],32)
  moves.append((active,*coords,dist))
w=max(1,(len(moves)+1).bit_length());groups=[]
def agree(a,b,c,d):
 return z.And(z.ULT(a,b)==z.ULT(c,d),(a==b)==(c==d))
for i,(a,x,y,u1,v1,d) in enumerate(moves):
 conflicts=[]
 for j,(b,xx,yy,uu,vv,e) in enumerate(moves[:i]):
  s.add(z.Implies(z.And(a,b),z.Or(u1!=uu,v1!=vv)))
  conflicts.append(z.And(b,z.Not(z.And(agree(x,xx,u1,uu),agree(y,yy,v1,vv)))))
 g=z.BitVec('group_%d'%i,w);best=bv(i,w)
 for k in reversed(range(i)):
  blocked=z.Or(*[z.And(c,groups[j]==bv(k,w)) for j,c in enumerate(conflicts)])
  best=z.If(blocked,best,bv(k,w))
 s.add(g==z.If(a,best,bv(len(moves),w)));groups.append(g)
score=fp(zero)
for h in look:score=z.fpAdd(rne,score,fp(h))
for k in range(len(moves)):
 mx=zero
 for i,(a,*_,d) in enumerate(moves):
  mx=z.If(z.And(a,groups[i]==bv(k,w),z.UGT(d,mx)),d,mx)
 score=z.fpAdd(rne,score,fp(mx))
s.add(z.ULE(z.fpToIEEEBV(score),bv(limit)))
build=time.monotonic()-start
r=s.check();result=dict(result=str(r),build_s=build,solve_s=time.monotonic()-start-build)
if r==z.sat:
 model=s.model();path=[model.eval(x,model_completion=True).as_long() for x in idxs]
 c=cost(table,path);assert 21*c<20*t['cost']
 sv=model.eval(z.fpToIEEEBV(score),model_completion=True).as_long()
 assert sv==bits(c),(sv,bits(c))
 result.update(witness=path,cost=c,ids_cost=t['cost'],verified_witness=True)
elif r==z.unknown:result['reason']=s.reason_unknown()
print(json.dumps(result),flush=True)
