import csv,json,random,hashlib
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parents[2];old=root/'results/v9study';out=root/'results/smt-reference-extended'
known={(Path(z['file']).name,z['seq']) for z in map(json.loads,(old/'claims.jsonl').open())}
pilot={(z['file'],z['seq']) for z in json.load((root/'results/smt-reference/plan.json').open())['samples']}
buckets=defaultdict(list);rng=random.Random(1612202702)
for p in sorted(old.glob('*_export.csv.jsonl')):
 rows=list(csv.DictReader(p.with_suffix('').open()))
 eligible={int(x['seq']):x for x in rows if int(x['jobs'])<=16 and (p.name,int(x['seq'])) not in known|pilot}
 for i,line in enumerate(p.open(),1):
  if i not in eligible:continue
  z=json.loads(line);assert z['seq']==i
  n=len(z['table']);q=sum(map(len,z['table']))
  if q>1500:continue
  label=(z['stage'],'1-4' if n<=4 else '5-8' if n<=8 else '9-16','<=500' if q<=500 else '501-1500')
  buckets[label].append(dict(file=p.name,seq=i,stage=z['stage'],jobs=n,options=q,expected='open',sha256=hashlib.sha256(line.encode()).hexdigest(),stratum=label))
selected=[]
for label,a in sorted(buckets.items()):
 rng.shuffle(a);selected.extend(a if label[-1]=='<=500' else a[:2])
rng.shuffle(selected)
with (out/'plan.json').open('x') as f:json.dump(dict(seed=1612202702,candidates={str(k):len(v) for k,v in buckets.items()},samples=selected,solver_timeout_ms=5000,process_wall_timeout_s=20,model_option_cap=1500),f,indent=2)
print('eligible strata:',{str(k):len(v) for k,v in buckets.items()},'selected',len(selected),flush=True)
