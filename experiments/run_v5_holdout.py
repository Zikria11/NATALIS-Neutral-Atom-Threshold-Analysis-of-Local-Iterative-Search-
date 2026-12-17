from run_v4_profile import *
import resource
inp=root/'benchmarks/v5-holdout'
dest=root/'results/v5-holdout'
arch=root/'benchmarks/ids-paper/architecture.json'
bins={'ids':exe['stock'],'v4':exe['stock'],'v5':root/'build/v5-cache/paper'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def trial(t):
 c,rep,alg,kind,cpu=t
 tag=f'{c}-{rep}-{alg}-{kind}';p=dest/(tag+'.csv')
 assert not p.exists()
 cmd=['timeout','-k','10s','300s','taskset','-c',str(cpu),'prlimit','--as=2621440000','--',str(bins[alg]),str(p),str(arch),str(inp/(c+'.qasm')),'-1' if alg=='ids' else '8','0' if alg=='ids' else '50',kind]
 start=time.monotonic()
 with (dest/(tag+'.log')).open('wb') as f:
  proc=subprocess.Popen(cmd,cwd=build,stdout=f,stderr=f,env={k:v for k,v in os.environ.items() if k!='BS_VERIFY_CACHE'})
  _,status,u=os.wait4(proc.pid,0);proc.returncode=os.waitstatus_to_exitcode(status)
 info=Path(str(p)+'.json')
 return dict(tag=tag,c=c,rep=rep,alg=alg,kind=kind,cpu=cpu,wall=time.monotonic()-start,rss=u.ru_maxrss,exit=proc.returncode,report=json.loads(info.read_text()) if info.exists() else {})
if __name__=='__main__':
 inp.mkdir();dest.mkdir()
 rng=random.Random(1612202611);rr=random.Random(1612202612)
 old={sha(p) for p in (root/'benchmarks').glob('*/*.qasm')}
 manifest={};tasks=[]
 for n in [24,80,160]:
  for family in ['matching','graph']:
   name=f'{family}-{n}'
   a=['OPENQASM 2.0;','include "qelib1.inc";',f'qreg q[{n}];']
   if family=='matching':
    a.extend(f'ry(pi/2) q[{q}];' for q in range(n))
    for _ in range(6):
     q=list(range(n));rng.shuffle(q)
     a.extend(f'cz q[{i}],q[{j}];' for i,j in zip(q[::2],q[1::2]))
     a.extend(f'ry(pi/4) q[{i}];' for i in range(n))
   else:
    a.extend(f'h q[{i}];' for i in range(n))
    edges=rng.sample([(i,j) for i in range(n) for j in range(i+1,n)],2*n)
    a.extend(f'cz q[{i}],q[{j}];' for i,j in edges)
   f=inp/(name+'.qasm');f.write_text('\n'.join(a)+'\n')
   assert sha(f) not in old
   manifest[name]=sha(f)
 for rep in [1,2,3]:
  circuits=list(manifest);rr.shuffle(circuits)
  for c in circuits:
   cpu=int(c.startswith('graph'))^(rep%2)
   block=[(c,rep,k,h,cpu) for k in bins for h in ['diagnostic','apply'] if k!='ids' or h=='diagnostic']
   rr.shuffle(block);tasks.extend(block)
 (inp/'plan.json').write_text(json.dumps(dict(inputs=manifest,arch=sha(arch),bins={k:sha(v) for k,v in bins.items()},tasks=tasks),indent=2))
 note('## V5 fresh synthetic benchmark\nFrozen V4 mode -1 (native IDS search only), V4 mode 8 and V5 cache mode 8. Same architecture, strict routing, queue 100. 50ms per stage, diagnostics and applied runs, three randomized repeats on each of six fresh circuits: matching and random graph states at 24/80/160 qubits. Two pinned CPU workers, CPU assignment alternates between repetitions. Inputs and plan benchmarks/v5-holdout. Compare diagnostics paired by stage; applied trace and compile times paired by circuit. Primary measures certification, median gap, movement and compilation cost. No independent standard-suite claim.')
 with ProcessPoolExecutor(1) as a,ProcessPoolExecutor(1) as b:
  count=0
  for rep in [1,2,3]:
   fs=[(a,b)[t[-1]].submit(trial,t) for t in tasks if t[1]==rep]
   for f in as_completed(fs):
    z=f.result();count+=1
    with (dest/'progress.jsonl').open('a') as file:file.write(json.dumps(z)+'\n')
    print(count,z['tag'],z['exit'],z['report'].get('valid'),round(z['wall'],2),flush=True)
