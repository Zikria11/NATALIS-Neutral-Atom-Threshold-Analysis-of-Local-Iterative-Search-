"""Check all new claims, and replay every distinct reported refutation witness."""
from pathlib import Path
import csv,json,sys
from collections import defaultdict,Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check import audit,cost
root=Path(__file__).resolve().parents[2];old=root/'results/v9study';out=root/'results/v14'
def claims(p):
 d=defaultdict(list)
 for line in p.open():
  z=json.loads(line);d[Path(z['file']).name,int(z['seq'])].append(z)
 return d
previous=claims(old/'claims.jsonl');p12=claims(root/'results/v12/claims.jsonl')
for k,v in p12.items():
 if k in previous:assert {x['status'] for x in previous[k]}=={x['status'] for x in v}
 else:previous[k]=v
p13=claims(root/'results/v13/claims.jsonl')
for k,v in p13.items():
 if k in previous:assert {x['status'] for x in previous[k]}=={x['status'] for x in v}
 else:previous[k]=v
now=claims(out/'claims.jsonl')
obs=defaultdict(set);n=0
for r in csv.DictReader((out/'run.csv').open()):
 n+=1
 if r['status']!='open':obs[Path(r['file']).name,int(r['seq'])].add(r['status'])
assert n==5507*12 and set(obs)==set(now)
for k,ss in obs.items():
 assert len(ss)==1 and ss=={x['status'] for x in now[k]}
 if k in previous:assert ss=={x['status'] for x in previous[k]}
pilot=[json.loads(l) for f in ('smt-reference','smt-reference-extended') for l in (root/f'results/{f}/progress.jsonl').open()]
for z in pilot:
 key=z['file'],z['seq']
 if key in obs and z['result'] in ('sat','unsat'):assert obs[key]=={'refuted' if z['result']=='sat' else 'certified'}
pending={k:[c for c in v if k not in previous or c['status']=='refuted'] for k,v in now.items()}
pending={k:v for k,v in pending.items() if v}
print('Previously checked stages',len(set(now)&set(previous)),'new decisive stages',len(set(now)-set(previous)),flush=True)
cnt=Counter();new=Counter()
for p in sorted(old.glob('*_export.csv.jsonl')):
 for i,line in enumerate(p.open(),1):
  k=p.name,i
  if k not in pending:continue
  z=json.loads(line);assert z['seq']==i
  for claim in pending.pop(k):
   if claim['status']=='refuted':
    u=cost(z['table'],z['ids']);assert u==z['cost'];v=cost(z['table'],claim['witness']);assert 21*v<20*u
   else:
    audit(dict(z,status=claim['status'],witness=[]))
   cnt[claim['status']]+=1
   if k not in previous:new[claim['status']]+=1
  if k not in previous: print('new',k,dict(new),flush=True)
 print(p.name,dict(cnt),flush=True)
assert not pending
print('PASS',n,'replayed',dict(cnt),'new claim instances',dict(new))
