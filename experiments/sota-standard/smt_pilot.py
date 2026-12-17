"""Fixed standard-only exact binary32 SMT comparison on tractable stratified subset."""
from pathlib import Path
import csv,json,hashlib,random,subprocess,time
from collections import defaultdict,Counter
root=Path(__file__).resolve().parents[2]
base=root/'results/v9study';out=root/'results/sota-standard/smt'
out.mkdir(exist_ok=False)
files=['graphstate-60','graphstate-100','graphstate-200','qaoa-50','vqe_two_local-50','qft-500','wstate-1000']
rng=random.Random(1612202732);buckets=defaultdict(list)
# Select without using new search outputs; use original verified export labels.
for f in files:
 p=base/(f+'_1_export.csv.jsonl')
 rows=list(csv.DictReader(p.with_suffix('').open()))
 for i,line in enumerate(p.open(),1):
  x=rows[i-1]
  if int(x['jobs'])>8:continue
  z=json.loads(line);assert z['seq']==i
  n=len(z['table']);q=sum(map(len,z['table']))
  if q>500:continue
  label=(x['status'],z['stage'],'1-4' if n<=4 else '5-8')
  buckets[label].append(dict(file=p.name,seq=i,stage=z['stage'],jobs=n,options=q,expected=x['status'],sha256=hashlib.sha256(line.encode()).hexdigest()))
selected=[]
for k,a in sorted(buckets.items()):
 rng.shuffle(a);selected.extend(a[:3 if k[0]=='open' else 2])
rng.shuffle(selected)
(out/'plan.json').write_text(json.dumps({'seed':1612202732,'candidates':{str(k):len(v) for k,v in buckets.items()},'samples':selected,'solver_timeout_ms':5000,'wall_cap_s':20},indent=2))
wanted=defaultdict(dict)
for i,x in enumerate(selected):wanted[x['file']][x['seq']]=(i,x)
for name,ws in wanted.items():
 for i,line in enumerate((base/name).open(),1):
  if i in ws:
   j,x=ws[i];assert hashlib.sha256(line.encode()).hexdigest()==x['sha256']
   (out/f'{j:02d}.json').write_text(line)
# C++ decision baseline with budget frontier on the exact same cases, no Python startup in solver time.
exe=root/'build/sota-standard/duel'
subprocess.run(['g++','-std=c++20','-O3','-fno-fast-math','-ffp-contract=off','-I',str(root/'build/sota-standard'),str(root/'experiments/sota-standard/duel.cpp'),'-o',str(exe)],check=True)
py=root/'envs/bsids-smt/bin/python';solver=root/'experiments/smt-reference/solve.py'
for i,x in enumerate(selected):
 fn=out/f'{i:02d}.json'
 t=time.monotonic()
 try:
  p=subprocess.run(['taskset','-c','2','prlimit','--as=1258291200','--',str(py),str(solver),str(fn)],capture_output=True,text=True,timeout=20)
  if p.returncode:r={'result':'error','exit':p.returncode,'stderr':p.stderr[-1200:]}
  else:r=json.loads(p.stdout)
 except subprocess.TimeoutExpired:r={'result':'wall-timeout'}
 r['wall_s']=time.monotonic()-t
 p=subprocess.run(['taskset','-c','2',str(exe),str(fn)],capture_output=True,text=True,timeout=30)
 assert p.returncode==0,p.stderr
 local=list(map(json.loads,p.stdout.splitlines()))
 # Reproduce all local witnesses with independent checker, check decisive agreement.
 import sys
 sys.path.insert(0,str(root/'experiments/v14'))
 from check import cost
 z=json.loads(fn.read_text())
 relevant=set()
 for v in local:
  if v['status']=='refuted':assert 21*cost(z['table'],v['witness'])<20*z['cost']
  if v['status']!='open':relevant.add(v['status'])
 if r['result']=='sat':relevant.add('refuted')
 elif r['result']=='unsat':relevant.add('certified')
 if x['expected']!='open':relevant.add(x['expected'])
 assert len(relevant)<=1,(x,r,local)
 record=dict(x,index=i,smt=r,local=local)
 with (out/'progress.jsonl').open('a') as f:f.write(json.dumps(record)+'\n')
 print(i+1,len(selected),x['file'],x['seq'],x['expected'],r['result'],round(r['wall_s'],3),flush=True)
print('PASS',len(selected),flush=True)
