import hashlib,json,os,random,subprocess,time,sys,csv
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
root=Path(__file__).resolve().parents[2]
suite=root/'benchmarks/ids-paper';work=root/'build/v9';exe=work/'paper'
out=root/'results/v9';fresh=root/'benchmarks/v9-fresh'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def source(c):return (fresh if c.startswith('new') else suite)/(c+'.qasm')
def run(t):
 c,rep,m,cpu=t;tag=f'{c}_{rep}_{m}';p=out/(tag+'.csv')
 assert not p.exists()
 env=os.environ.copy();env.pop('BS9_EXPORT',None)
 if m=='export':env['BS9_EXPORT']=str(p)+'.jsonl'
 cmd=['timeout','300','taskset','-c',str(cpu),'prlimit','--as=2621440000','--',str(exe),str(p),str(suite/'architecture.json'),str(source(c)),dict(ids='-1',plain='1',v9='2',export='2')[m],'2','diagnostic']
 start=time.monotonic()
 with (out/(tag+'.log')).open('w') as log:proc=subprocess.run(cmd,cwd=root/'build/baseline',env=env,stdout=log,stderr=log)
 info=Path(str(p)+'.json');r=json.loads(info.read_text()) if info.exists() else {}
 z=dict(tag=tag,c=c,rep=rep,m=m,cpu=cpu,wall=time.monotonic()-start,exit=proc.returncode,report=r)
 if not proc.returncode and r.get('valid'):z['trace']=sha(Path(str(p)+'.naviz'))
 return z
def generate():
 fresh.mkdir()
 rng=random.Random(1612202661)
 old={sha(f) for f in (root/'benchmarks').glob('*/*.qasm')}
 for n in (24,48,80,120):
  for family in (['a','b','match'] if n in (24,80) else ['a','b']):
   q=['OPENQASM 2.0;','include "qelib1.inc";',f'qreg q[{n}];']
   if family=='match':
    q.extend(f'ry(pi/2) q[{i}];' for i in range(n))
    for _ in range(6):
     a=list(range(n));rng.shuffle(a)
     q.extend(f'cz q[{i}],q[{j}];' for i,j in zip(a[::2],a[1::2]))
     q.extend(f'ry(pi/4) q[{i}];' for i in range(n))
   else:
    q.extend(f'h q[{i}];' for i in range(n))
    q.extend(f'cz q[{i}],q[{j}];' for i,j in rng.sample([(i,j) for i in range(n) for j in range(i+1,n)],2*n))
   f=fresh/f'new-{family}-{n}.qasm';f.write_text('\n'.join(q)+'\n');assert sha(f) not in old
if __name__=='__main__':
 mode=sys.argv[1]
 if mode=='fresh':generate()
 cs=sorted(f.stem for f in fresh.glob('*.qasm'))
 standard=['graphstate-60','graphstate-100','graphstate-200','qaoa-50','vqe_two_local-50','wstate-1000','qft-500']
 if mode=='standard':cs=standard
 if mode=='export':cs+=standard
 assert mode in ['fresh','standard','export']
 rr=random.Random(1612202662);tasks=[]
 for rep in range(1,4 if mode=='fresh' else 2):
  order=cs.copy();rr.shuffle(order)
  for c in order:
   block=[(c,rep,m,(cs.index(c)+rep)%2) for m in (['export'] if mode=='export' else ['ids','plain','v9'])]
   rr.shuffle(block);tasks+=block
 with (out/(mode+'-plan.json')).open('x') as f:json.dump(dict(binary=sha(exe),inputs={c:sha(source(c)) for c in cs},architecture=sha(suite/'architecture.json'),tasks=tasks),f,indent=2)
 with ProcessPoolExecutor(1) as a,ProcessPoolExecutor(1) as b:
  done=0
  for rep in sorted({t[1] for t in tasks}):
   for f in as_completed([(a,b)[t[-1]].submit(run,t) for t in tasks if t[1]==rep]):
    z=f.result();done+=1
    with (out/(mode+'.jsonl')).open('a') as log:log.write(json.dumps(z)+'\n')
    print(done,z['tag'],z['exit'],z['report'].get('valid'),flush=True)
