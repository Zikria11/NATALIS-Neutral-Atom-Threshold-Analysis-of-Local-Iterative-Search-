from pathlib import Path
import csv,json,math,os,random,shlex,statistics as st,subprocess,time,collections,traceback
root=Path(__file__).resolve().parents[1];build=root/'build/baseline';work=root/'build/v3-sota';work.mkdir(exist_ok=True)
out=root/'results/v3-sota';out.mkdir(exist_ok=False)
handoff=root/'docs/CONTINUE_IN_NEW_CHAT.md'
def record(s):
 print(s,flush=True)
 with handoff.open('a') as f:f.write('\n'+s+'\n')
def pct(x,p):
 x=sorted(x);i=(len(x)-1)*p;j=int(i);return x[j]+(x[min(j+1,len(x)-1)]-x[j])*(i-j)
def run():
 sources={n:f'controlled-multiobjective/{n}.cpp' for n in ('erasure','sma','smaplus','beam','focal','dswa')}
 sources.update(v2='adaptive-erasure/adaptive.cpp',v3='memory-adaptive/memory.cpp')
 cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
 args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
 flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
 link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
 for name,src in sources.items():
  s=(root/'build'/src).read_text()
  assert s.count('2026121519')==1
  # Freeze fresh seed and sizes. No changes to search or controller parameters.
  s=s.replace('2026121519','2026121524')
  for old,new in [(6,8),(10,12),(14,16),(18,20),(24,28)]:
   # Replace the full size-list only below, not other occurrences.
   pass
  if name in ('v2','v3'):
   old='std::vector<size_t>{6,10,14,18,24}';new='std::vector<size_t>{8,12,16,20,28}'
  else:
   old='{size_t(6),size_t(10),size_t(14),size_t(18),size_t(24)}';new='{size_t(8),size_t(12),size_t(16),size_t(20),size_t(28)}'
  assert s.count(old)==1
  s=s.replace(old,new)
  cpp=work/(name+'.cpp');cpp.write_text(s);obj=work/(name+'.o');exe=work/name
  print('Compiling',name,flush=True)
  subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
  subprocess.run([link[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
 configs=[('v1','erasure',0),('v2','v2',3),('v3_lazy','v3',4),('sma100','sma',100),('sma1000','sma',1000),('smaplus100','smaplus',100),('smaplus1000','smaplus',1000),('beam_stack','beam',0),('bulb','beam',1),('cabs','beam',2),('focal_astar','focal',0),('dps','focal',1),('ees','focal',2),('xdp','dswa',0),('xup','dswa',1),('dswa_angle','dswa',2)]
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 rng=random.Random(2026121525);results=[]
 for rep in range(1,3):
  block=[(name,family,selector,arch,budget) for name,family,selector in configs for arch in ('original','wide') for budget in (10,50)];rng.shuffle(block)
  for name,family,selector,arch,budget in block:
   tag=f'r{rep}-{arch}-{budget}-{name}';p=out/(tag+'.csv')
   cmd=[str(work/family),str(p),arch,str(selector),str(budget)]+(['test'] if family in ('v2','v3') else [])
   start=time.monotonic()
   with (out/(tag+'.log')).open('wb') as f:
    pid=os.fork()
    if pid==0:
     try:os.chdir(build);os.dup2(f.fileno(),1);os.dup2(f.fileno(),2);os.execv(cmd[0],cmd)
     finally:os._exit(127)
    _,status,usage=os.wait4(pid,0)
   rows=list(csv.DictReader(p.open())) if p.exists() else []
   row=dict(rep=rep,arch=arch,budget=budget,algorithm=name,exit=os.waitstatus_to_exitcode(status),stages=len(rows),wall_s=time.monotonic()-start,cpu_s=usage.ru_utime+usage.ru_stime,peak_rss_kib=usage.ru_maxrss,cert=sum(int(x['certified']) for x in rows),mean_reduction_pct=100*st.mean(1-float(x['upper'])/float(x['ids_cost']) for x in rows) if rows else None)
   results.append(row);(out/'measurements.json').write_text(json.dumps(results,indent=2)+'\n')
   print(f'{len(results)}/128',row,flush=True)
   if row['exit']!=0 or len(rows)!=120:raise RuntimeError('Incomplete process '+repr(row))
  record(f'V3 SOTA-oriented fresh benchmark: block {rep}/2 complete, {len(results)}/128 processes, no process failures.')
 # Aggregate across paired circuits; IDS baseline costs checked for identical placement tree inputs.
 by=collections.defaultdict(list);raw={}
 for m in results:
  tag=f"r{m['rep']}-{m['arch']}-{m['budget']}-{m['algorithm']}"
  rows=list(csv.DictReader((out/(tag+'.csv')).open()))
  raw[(m['rep'],m['arch'],m['budget'],m['algorithm'])]=rows
  by[(m['budget'],m['algorithm'],m['rep'])].append((m,rows))
 for (rep,arch,budget,alg),z in raw.items():
  v=raw[(rep,arch,budget,'v3_lazy')]
  assert all(all(x[k]==y[k] for k in ('case','stage','jobs','ids_cost')) for x,y in zip(z,v)),(rep,arch,budget,alg)
 metrics=collections.defaultdict(list)
 for (budget,alg,rep),parts in by.items():
  rows=[x for _,r in parts for x in r];assert len(rows)==240
  gap=[100*(float(x['upper'])/float(x['lower'])-1) for x in rows]
  t=[int(x['microseconds'])/1000 for x in rows]
  reduction=[100*(1-float(x['upper'])/float(x['ids_cost'])) for x in rows]
  # Original IDS is incumbent; noncertifying reference represented by U=IDS cost and root lower bound, with no extra search.
  metrics[(budget,alg)].append(dict(cert=sum(int(x['certified']) for x in rows),mean_reduction_pct=st.mean(reduction),improved=sum(x>1e-7 for x in reduction),worse=sum(x<-1e-7 for x in reduction),median_gap_pct=st.median(gap),p90_gap_pct=pct(gap,.9),wall_s=sum(m['wall_s'] for m,_ in parts),cpu_s=sum(m['cpu_s'] for m,_ in parts),search_s=sum(t)/1000,p95_ms=pct(t,.95),overruns=sum(x>1.1*budget for x in t),peak_rss_mib=max(m['peak_rss_kib'] for m,_ in parts)/1024,expansions=sum(int(x['expansions']) for x in rows)))
 table=[dict(budget=budget,algorithm=alg,**{k:st.median(x[k] for x in reps) for k in reps[0]},replicates=reps) for (budget,alg),reps in metrics.items()]
 def vec(x):return (-x['cert'],-x['mean_reduction_pct'],x['median_gap_pct'],x['p90_gap_pct'],x['wall_s'],x['p95_ms'],x['peak_rss_mib'])
 for x in table:
  x['dominated_by']=[y['algorithm'] for y in table if y['budget']==x['budget'] and all(a<=b for a,b in zip(vec(y),vec(x))) and any(a<b for a,b in zip(vec(y),vec(x)))]
  x['pareto']=not x['dominated_by']
 # Circuit-cluster paired bootstrap. Average the two timing repeats before resampling 20 circuit IDs, both architectures and stages together.
 for budget in (10,50):
  for alg,_,_ in configs:
   if alg=='v3_lazy':continue
   clusters=collections.defaultdict(list)
   for rep in (1,2):
    for arch in ('original','wide'):
     for x,y in zip(raw[(rep,arch,budget,'v3_lazy')],raw[(rep,arch,budget,alg)]):
      clusters[int(x['case'])].append((int(x['certified'])-int(y['certified']),100*(float(y['upper'])-float(x['upper']))/float(x['ids_cost'])))
   vals=[(sum(x[0] for x in z),sum(x[1] for x in z),len(z)) for z in clusters.values()]
   assert len(vals)==20
   br=random.Random(2026121526);draw=[]
   for _ in range(3000):
    sample=br.choices(vals,k=len(vals));n=sum(x[2] for x in sample);draw.append((100*sum(x[0] for x in sample)/n,sum(x[1] for x in sample)/n))
   row=next(x for x in table if x['budget']==budget and x['algorithm']==alg)
   row['v3_cert_diff_pp_ci95']=[pct([x[0] for x in draw],p) for p in (.025,.975)]
   row['v3_cost_reduction_diff_pp_ci95']=[pct([x[1] for x in draw],p) for p in (.025,.975)]
 table.sort(key=lambda x:(x['budget'],-x['cert'],x['algorithm']))
 (root/'results/processed/v3-sota-summary.json').write_text(json.dumps(table,indent=2,allow_nan=False)+'\n')
 report=['## V3 fresh comparison completed','', '128 successful timed runs; 15,360 placement evaluations on 240 fresh stages (20 new circuits x six stages x two architectures), same local objective. Two randomized repetitions.','']
 for budget in (10,50):
  report += [f'### {budget} ms','', '|Algorithm|Cert / 240|Mean reduction %|Median gap %|P90 gap %|Wall s|Peak RSS MiB|Pareto|','|---|---:|---:|---:|---:|---:|---:|---|']
  for x in table:
   if x['budget']==budget:report.append(f"|{x['algorithm']}|{x['cert']:g}|{x['mean_reduction_pct']:.3f}|{x['median_gap_pct']:.3f}|{x['p90_gap_pct']:.3f}|{x['wall_s']:.3f}|{x['peak_rss_mib']:.2f}|{'yes' if x['pareto'] else 'no'}|")
  report+=['']
 report+=['Limitations: all algorithms use same IDS seed incumbent, same lower bound and candidate tree. Original IDS is not a certifying algorithm; cost reduction is relative to it, not a standalone timing comparison. General search methods are independently coded adaptations, not optimized published implementations. Fresh randomized circuits within same two synthetic architecture families, not diverse application benchmarks. Soft deadline, actual RSS not hard byte cap, no calibrated physical fidelity or end-to-end v3 comparison. Cluster bootstrap is descriptive; no multiplicity correction. No SOTA claim from this alone.']
 (root/'results/processed/v3-sota-summary.md').write_text('\n'.join(report)+'\n')
 record('\n'.join(report))
try:run()
except Exception:
 record('V3 SOTA-oriented benchmark failed; preserve logs and partial data. Diagnosis: '+traceback.format_exc());raise
