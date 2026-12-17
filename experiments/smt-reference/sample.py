import csv,json,random,hashlib
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parents[2];old=root/'results/v9study';out=root/'results/smt-reference'
known={(Path(z['file']).name,z['seq']):z['status'] for z in map(json.loads,(old/'claims.jsonl').open())}
buckets=defaultdict(list);rng=random.Random(1612202691)
for p in sorted(old.glob('*_export.csv.jsonl')):
 rows=list(csv.DictReader(p.with_suffix('').open()))
 eligible={int(x['seq']):x for x in rows if int(x['jobs'])<=8}
 for i,line in enumerate(p.open(),1):
  if i not in eligible:continue
  z=json.loads(line);assert z['seq']==i
  s=known.get((p.name,i),'open');n=len(z['table']);q=sum(map(len,z['table']))
  # Cap model-construction complexity, not selected by solver result.
  if q>500:continue
  label=(s,z['stage'],'1-4' if n<=4 else '5-8')
  buckets[label].append(dict(file=p.name,seq=i,stage=z['stage'],jobs=n,options=q,expected=s,sha256=hashlib.sha256(line.encode()).hexdigest()))
selected=[]
for label,a in sorted(buckets.items()):
 rng.shuffle(a)
 count=3 if label[0]=='open' else 1
 selected.extend(a[:count])
print('eligible strata:',{str(k):len(v) for k,v in buckets.items()},flush=True)
rng.shuffle(selected)
with (out/'plan.json').open('x') as f:json.dump(dict(seed=1612202691,candidates={str(k):len(v) for k,v in buckets.items()},samples=selected,solver_timeout_ms=5000,process_wall_timeout_s=20,model_option_cap=500),f,indent=2)
print('selected',len(selected),flush=True)
