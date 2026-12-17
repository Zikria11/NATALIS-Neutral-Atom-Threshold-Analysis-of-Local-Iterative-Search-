import json,subprocess,hashlib,os
from collections import Counter
from pathlib import Path
root=Path(__file__).resolve().parents[2]
out=root/'results/model-audit';out.mkdir(exist_ok=False)
ids=root/'results/v14-heldout'
arch=root/'benchmarks/ids-paper/architecture.json'
fresh=root/'benchmarks/v14-fresh'
exe=root/'build/model-audit/paper'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
totals=Counter();records=[]
for x in json.loads((fresh/'manifest.json').read_text()):
 c=x['name'];p=out/(c+'.csv');log=out/(c+'.log')
 assert sha(fresh/(c+'.qasm'))==x['sha256']
 env={k:v for k,v in os.environ.items() if k not in ['BS9_ALL','BS9_EXPORT']}
 with log.open('w') as f:
  r=subprocess.run(['timeout','300','taskset','-c','2','prlimit','--as=2621440000','--',str(exe),str(p),str(arch),str(fresh/(c+'.qasm')),'5','2','diagnostic'],cwd=root/'build/baseline',env=env,stdout=f,stderr=f)
 assert r.returncode==0,(c,r.returncode)
 assert json.loads(Path(str(p)+'.json').read_text())['valid']
 assert sha(Path(str(p)+'.naviz'))==sha(ids/(c+'_1_ids.csv.naviz'))
 counts=Counter()
 for l in log.open():
  if l.startswith('BSMODEL,'):
   _,seq,stage,n,pr,op,feas,de=l.strip().split(',')
   counts['stages']+=1;counts[stage+'_stages']+=1
   for k,v in zip(('prefixes','options','feasible','deadends'),(pr,op,feas,de)):counts[k]+=int(v)
  elif l.startswith('BSMODEL_SKIP,'):
   counts['skipped_'+l.strip().split(',')[-1]]+=1
 assert counts['stages']>0
 totals.update(counts);records.append(dict(circuit=c,**counts));print(records[-1],flush=True)
(out/'summary.json').write_text(json.dumps(dict(totals=dict(totals),circuits=records),indent=2))
