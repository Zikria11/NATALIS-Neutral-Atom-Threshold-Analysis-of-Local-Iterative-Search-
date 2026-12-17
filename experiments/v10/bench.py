import csv,hashlib,json,os,random,subprocess,time,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
root=Path(__file__).resolve().parents[2];out=root/'results/v10';fresh=root/'benchmarks/v10-fresh'
arch=root/'benchmarks/ids-paper/architecture.json';exe=root/'build/v10/paper'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(t):
 c,rep,m,cpu=t;tag=f'{c}_{rep}_{m}';p=out/(tag+'.csv')
 assert not p.exists()
 env={k:v for k,v in os.environ.items() if k not in ['BS9_ALL','BS9_EXPORT']}
 if m=='export':env['BS9_EXPORT']=str(p)+'.jsonl'
 cmd=['timeout','300','taskset','-c',str(cpu),'prlimit','--as=2621440000','--',str(exe),str(p),str(arch),str(fresh/(c+'.qasm')),str(dict(ids=-1,v9=2,v10=3,export=3)[m]),'2','diagnostic']
 start=time.monotonic()
 with (out/(tag+'.log')).open('w') as f:proc=subprocess.run(cmd,cwd=root/'build/baseline',env=env,stdout=f,stderr=f)
 info=Path(str(p)+'.json');r=json.loads(info.read_text()) if info.exists() else {}
 z=dict(tag=tag,c=c,rep=rep,m=m,cpu=cpu,wall=time.monotonic()-start,exit=proc.returncode,report=r)
 if not proc.returncode and r.get('valid'):z['trace']=sha(Path(str(p)+'.naviz'))
 return z
if __name__=='__main__':
 manifest=json.loads((fresh/'manifest.json').read_text());assert len(manifest)==8
 cs=[x['name'] for x in manifest];assert all(sha(fresh/(r['name']+'.qasm'))==r['sha256'] for r in manifest)
 rng=random.Random(1612202672);tasks=[]
 for rep in [1,2,3,4]:
  order=cs.copy();rng.shuffle(order)
  for c in order:
   group=[(c,rep,m,(cs.index(c)+rep)%2) for m in (['ids','v9','v10'] if rep<4 else ['export'])]
   rng.shuffle(group);tasks+=group
 plan=dict(binary=sha(exe),arch=sha(arch),inputs=manifest,tasks=tasks)
 with (out/'plan.json').open('x') as f:json.dump(plan,f,indent=2)
 done=0
 with ProcessPoolExecutor(1) as a,ProcessPoolExecutor(1) as b:
  for rep in [1,2,3,4]:
   for f in as_completed([(a,b)[t[-1]].submit(run,t) for t in tasks if t[1]==rep]):
    z=f.result();done+=1
    with (out/'progress.jsonl').open('a') as log:log.write(json.dumps(z)+'\n')
    print(done,z['tag'],z['exit'],z['report'].get('valid'),round(z['wall'],2),flush=True)
