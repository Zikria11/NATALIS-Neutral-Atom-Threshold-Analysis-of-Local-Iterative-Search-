from pathlib import Path
import csv,json,time,os,random,subprocess,statistics,math,traceback,hashlib
from concurrent.futures import ProcessPoolExecutor,as_completed
root=Path(__file__).resolve().parents[1]
out=root/'results/v4-profile'
build=root/'build/baseline'
exe={'stock':root/'build/deadline-guard/paper','profile':root/'build/v4-profile/paper'}
budgets={'stock':[10,50,100,250,500,1000],'profile':[10,50,1000]}
cs=['matching-24-1','matching-60-1','matching-120-1','matching-240-1','matching-480-1','graphstate-500']
cols=['inv_ns','child_ns','bound_ns','sort_ns','queue_ns']
def note(msg):
 print(msg,flush=True)
 with (root/'docs/CONTINUE_IN_NEW_CHAT.md').open('a') as f:f.write('\n'+msg+'\n')
def read(p):
 with p.open() as f:return list(csv.DictReader(f))
def run(task):
 c,b,m,cpu=task
 tag=f'{c}-{b}-{m}';p=out/(tag+'.csv')
 inp=root/'benchmarks'/('v4-validation' if c.startswith('matching') else 'ids-paper')
 cmd=['timeout','-k','10s','600s','taskset','-c',str(cpu),'prlimit','--as=2621440000','--',str(exe[m]),str(p),str(root/'benchmarks/ids-paper/architecture.json'),str(inp/(c+'.qasm')),'8',str(b),'diagnostic']
 start=time.monotonic()
 with (out/(tag+'.log')).open('wb') as f:subprocess.run(cmd,stdout=f,stderr=f,cwd=build,check=True)
 assert json.loads(Path(str(p)+'.json').read_text())['valid']
 a=read(p);ref=read(root/f'results/weighted-capacity/{c}-10-8.csv')
 assert len(a)==len(ref)>0
 for x,y in zip(a,ref):
  assert all(x[k]==y[k] for k in ['case','stage','jobs','ids_cost']) and int(x['budget'])==b
  assert 0<float(x['lower'])<=float(x['upper'])+1e-5<=float(x['ids_cost'])+2e-5
  if m=='profile':
   assert 0<sum(int(x[k]) for k in cols)<=1000*(int(x['microseconds'])+1)
   assert 0<=int(x['completed'])<=int(x['expansions']) and (int(x['first_ns'])>=0)==(int(x['completed'])>0)
 return dict(tag=tag,cpu=cpu,wall=round(time.monotonic()-start,3),stages=len(a),cert=sum(int(x['certified']) for x in a))
if __name__=='__main__':
 assert all(os.access(p,os.X_OK) and p.stat().st_size>0 for p in exe.values())
 out.mkdir(exist_ok=False)
 note('## V4 profiling and budget sweep, 16 Dec 2026\nDevelopment diagnostic only. Six reused circuits, one trial per condition. Stock mode 8 at 10/50/100/250/500/1000 ms, separate timed copy at 10/50/1000 ms. Timers include interrupted calls. Completed counts full child insertion, first_ns is elapsed from stage search start to first completed expansion (-1 if none). Two pinned workers, shared system, timer overhead possible. See experiments/build_v4_profile.py and run_v4_profile.py. Logs and measurements under results/v4-profile. No changes to frozen V4.')
 try:
  tasks=[(c,b,m,cs.index(c)%2) for m in budgets for b in budgets[m] for c in cs]
  random.Random(16122026).shuffle(tasks)
  (out/'plan.json').write_text(json.dumps(dict(tasks=tasks,sha256={m:hashlib.sha256(p.read_bytes()).hexdigest() for m,p in exe.items()}),indent=2))
  done=[]
  def save(z):
   done.append(z);print(len(done),z,flush=True)
   with (out/'progress.jsonl').open('a') as f:f.write(json.dumps(z)+'\n')
  for m in ('profile','stock'):
   t=(cs[0],10,m,0);tasks.remove(t);save(run(t))
  print('Pilot checks passed',flush=True)
  with ProcessPoolExecutor(1) as a,ProcessPoolExecutor(1) as b:
   futures=[(a,b)[t[-1]].submit(run,t) for t in tasks]
   for f in as_completed(futures):
    try:save(f.result())
    except Exception:traceback.print_exc()
  assert len(done)==54
  subprocess.run(['python3',str(root/'experiments/summarize_v4_profile.py')],check=True)
 except Exception:
  note('V4 profiling stopped, preserve raw data: '+traceback.format_exc());raise
