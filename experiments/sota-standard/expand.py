"""Incremental extension on every remaining standard generated input (sequential)."""
from pathlib import Path
import csv,hashlib,json,os,subprocess,time
root=Path(__file__).resolve().parents[2]
bench=root/'benchmarks/ids-paper';out=root/'results/sota-standard/extended'
with (root/'logs/sota-standard-smt.log').open('w') as log:
 subprocess.run(['python3','-u',str(root/'experiments/sota-standard/smt_pilot.py')],cwd=root,stdout=log,stderr=log,check=True)
out.mkdir(exist_ok=False)
manifest=json.loads((bench/'manifest.json').read_text())
previous={'graphstate-60','graphstate-100','graphstate-200','qaoa-50','vqe_two_local-50','qft-500','wstate-1000'}
# All remaining original-paper sizes are attempted, priority to sixth family and one size per family.
first=['qpeexact-500','graphstate-80','wstate-500','qaoa-100','vqe_two_local-100','qft-1000']
inputs={x['name']:x for x in manifest['circuits'] if x['name'] not in previous and x['status']=='ready'}
order=first+[x for x in inputs if x not in first]
assert set(order)==set(inputs)
(out/'plan.json').write_text(json.dumps({'order':order,'inputs':inputs,'budgets_ms':[2,10],'reps':3,'export_wall_cap_s':600,'export_address_space_bytes':2621440000},indent=2))
arch=bench/'architecture.json';exe=root/'build/v14-heldout/paper';solver=root/'build/sota-standard/run'
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def call(cmd,log,**kw):
 with log.open('w') as f:
  return subprocess.run(cmd,stdout=f,stderr=f,**kw).returncode
def write(r):
 with (out/'progress.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
 print(json.dumps(r),flush=True)
for c in order:
 d=out/c;d.mkdir();p=d/(c+'_export.csv');e=Path(str(p)+'.jsonl')
 x=inputs[c];qasm=bench/(c+'.qasm');assert h(qasm)==x['sha256']
 env={k:v for k,v in os.environ.items() if k not in ['BS9_ALL','BS9_EXPORT']}
 env.update(BS9_ALL='1',BS9_EXPORT=str(e))
 cmd=['timeout','600','taskset','-c','2','prlimit','--as=2621440000','--',str(exe),str(p),str(arch),str(qasm),'5','2','diagnostic']
 start=time.monotonic();rc=call(cmd,d/'export.log',cwd=root/'build/baseline',env=env)
 rec={'circuit':c,'phase':'export','exit':rc,'wall_s':time.monotonic()-start}
 if rc!=0 or not Path(str(p)+'.json').exists():
  write(dict(rec,status='failed'));continue
 r=json.loads(Path(str(p)+'.json').read_text())
 if not r.get('valid'):
  write(dict(rec,status='invalid'));continue
 # Earlier strict trace if present; if unavailable or different, run same executable strict.
 trace=Path(str(p)+'.naviz');old=root/'results/ids-paper'/(c+'-ids.csv.naviz')
 match=old.exists() and h(old)==h(trace)
 if not match:
  native=d/'native.csv';env.pop('BS9_ALL',None);env.pop('BS9_EXPORT',None)
  cmd=['timeout','600','taskset','-c','2','prlimit','--as=2621440000','--',str(exe),str(native),str(arch),str(qasm),'-1','2','diagnostic']
  rc2=call(cmd,d/'native.log',cwd=root/'build/baseline',env=env)
  match=rc2==0 and Path(str(native)+'.naviz').exists() and h(Path(str(native)+'.naviz'))==h(trace) and json.loads(Path(str(native)+'.json').read_text()).get('valid')
 if not match:
  write(dict(rec,status='trace_mismatch'));continue
 # Check export all-stage alignment without exhausting memory by parsing the huge table once at a time.
 with p.open() as f:rows=list(csv.DictReader(f))
 count=0
 with e.open() as f:
  for i,l in enumerate(f,1):
   z=json.loads(l);q=rows[i-1];assert int(q['seq'])==z['seq']==i and z['stage']==q['stage'] and len(z['table'])==int(q['jobs']);count=i
 assert count==len(rows)
 write(dict(rec,status='valid',stages=count,trace=h(trace),export_bytes=e.stat().st_size))
 for ms in (2,10):
  prefix=d/f'budget-{ms}';args=['taskset','-c','2',str(solver),str(ms),'3',str(prefix),str(e)]
  t=time.monotonic();rc=call(args,d/f'budget-{ms}.log',cwd=root)
  if rc:
   write(dict(circuit=c,phase='search',budget=ms,status='failed',exit=rc,wall_s=time.monotonic()-t));continue
  rc=call(['python3',str(root/'experiments/sota-standard/analyze.py'),str(prefix)+'.csv','3',str(count)],d/f'budget-{ms}-summary.log',cwd=root)
  if rc:
   write(dict(circuit=c,phase='analysis',budget=ms,status='failed',exit=rc));continue
  rc=call(['taskset','-c','2','python3',str(root/'experiments/sota-standard/verify.py'),str(prefix)+'.csv'],d/f'budget-{ms}-verify.log',cwd=root)
  write(dict(circuit=c,phase='search',budget=ms,status='verified' if rc==0 else 'verify_failed',exit=rc,wall_s=time.monotonic()-t,stages=count))
  if rc:raise RuntimeError('verification failed: '+c)
