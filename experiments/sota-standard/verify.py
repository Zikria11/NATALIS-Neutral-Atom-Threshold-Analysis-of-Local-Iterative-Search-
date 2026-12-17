import csv,json,signal,sys
from collections import defaultdict,Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v14'))
from check import audit,cost
known={}
for src in ('v9study','v12','v13','v14'):
 for x in map(json.loads,open(f'results/{src}/claims.jsonl')):
  k=Path(x['file']).name,x['seq']
  assert known.get(k,x['status'])==x['status'];known[k]=x['status']
p=Path(sys.argv[1]);obs=defaultdict(set);paths={}
for r in csv.DictReader(p.open()):
 f=Path(r['file']);paths[f.name]=f;k=f.name,int(r['seq'])
 if r['status']!='open':obs[k].add(r['status'])
claim=defaultdict(list)
for r in map(json.loads,p.with_suffix('.claims.jsonl').open()):
 k=Path(r['file']).name,r['seq'];claim[k].append(r)
assert set(obs)==set(claim)
for k,v in obs.items():
 assert len(v)==1 and v=={x['status'] for x in claim[k]}
 if k in known:assert {known[k]}==v
def timeout(a,b):raise TimeoutError('independent replay budget')
signal.signal(signal.SIGALRM,timeout)
counts=Counter();unchecked=[]
for name,fp in paths.items():
 for i,l in enumerate(fp.open(),1):
  k=name,i
  if k not in claim:continue
  rows=claim.pop(k);z=json.loads(l);assert z['seq']==i
  assert cost(z['table'],z['ids'])==z['cost']
  for r in rows:
   if r['status']=='refuted':
    assert 21*cost(z['table'],r['witness'])<20*z['cost'];counts['witness']+=1
   elif k in known:counts['previous_cert']+=1
   else:
    try:
     signal.alarm(10);audit(dict(z,status='certified',witness=[]));counts['new_cert']+=1
    except TimeoutError:unchecked.append(k);counts['unchecked_cert']+=1
    finally:signal.alarm(0)
 print(name,dict(counts),flush=True)
assert not claim
z=dict(counts=dict(counts),unchecked=unchecked,distinct_decisive=len(obs))
p.with_suffix('.verification.json').write_text(json.dumps(z,indent=2))
print('PASS NO CONTRADICTIONS',z,flush=True)
