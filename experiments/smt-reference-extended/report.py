import csv,json
from pathlib import Path
from collections import Counter,defaultdict
root=Path(__file__).resolve().parents[2];out=root/'results/smt-reference-extended'
p=json.loads((out/'plan.json').read_text());rows=[json.loads(x) for x in (out/'progress.jsonl').open()]
assert len(rows)==len(p['samples'])
assert all(r['sha256']==p['samples'][i]['sha256'] and r['index']==i for i,r in enumerate(rows))
prior=defaultdict(set)
for r in csv.DictReader((root/'results/v12/run.csv').open()):
 if r['status']!='open':prior[Path(r['file']).name,int(r['seq'])].add(r['status'])
counts=Counter();strata=defaultdict(Counter);agreement=Counter()
for r in rows:
 result=r['result'];key=(r['file'],r['seq']);counts[result]+=1;strata[':'.join(r['stratum'])][result]+=1
 if result=='sat':assert r['verified_witness']
 if result in ('sat','unsat'):
  target='refuted' if result=='sat' else 'certified'
  if prior[key]:
   assert prior[key]=={target},(r,prior[key]);agreement[target]+=1
  else:agreement['previously_open_'+target]+=1
 print(r['file'],r['seq'],r['stage'],r['jobs'],r['options'],result,round(r['wall_s'],2),sorted(prior[key]))
summary=dict(n=len(rows),counts=dict(counts),strata={k:dict(v) for k,v in strata.items()},v12_agreement=dict(agreement),wall=sum(r['wall_s'] for r in rows))
print(json.dumps(summary,indent=2))
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
