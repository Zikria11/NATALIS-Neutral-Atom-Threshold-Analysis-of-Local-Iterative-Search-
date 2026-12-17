from pathlib import Path
import csv,json,math,os,random,shlex,statistics as st,subprocess,time,collections
root=Path(__file__).resolve().parents[1];build=root/'build/baseline';work=root/'build/memory-adaptive';work.mkdir(exist_ok=True)
out=root/'results/memory-adaptive';out.mkdir(exist_ok=False)
handoff=root/'docs/CONTINUE_IN_NEW_CHAT.md'
def log(s):
 print(s,flush=True)
 with handoff.open('a') as f:f.write('\n'+s+'\n')
source=(root/'build/adaptive-erasure/adaptive.cpp').read_text()
direct=(root/'build/selective/cert_pilot.cpp').read_text()
source=source.replace('using Mask=std::vector<std::vector<uint8_t>>;','using Mask=std::vector<std::vector<bool>>;')
assert source.count('using Mask=std::vector<std::vector<bool>>;')==2
for typ in ('GateNode','AtomNode'):
 a=direct.index('    const auto directChild=',direct.index('using N='+typ+';'))
 b=direct.index('    const auto strong=',a)
 i=source.index('    const auto strong=',source.index('using N='+typ+';'))
 source=source[:i]+direct[a:b]+source[i:]
source=source.replace('struct Entry{Ptr p;float b;std::shared_ptr<const Mask> mask;};','struct Entry{Ptr p;float b;std::shared_ptr<const Mask> mask;uint16_t option;bool lazy;};')
source=source.replace('size_t serial=0,proofSteps=0,diveSteps=0,switches=0,epochs=0;','size_t serial=0,proofSteps=0,diveSteps=0,switches=0,epochs=0,replayed=0,evicted=0;\n        const size_t cap=mode==5?1000:mode==6?4000:mode==7?16:50000;')
old='''size_t id=serial++;live.emplace(id,Entry{std::move(p),b,std::move(mask)});order.emplace(b,id);
          peakPending=std::max(peakPending,live.size());'''
new='''const bool lazy=mode>=4&&p->parent!=nullptr;
          const uint16_t option=lazy?p->option:0;
          Ptr stored=lazy?p->parent:p;
          size_t id=serial++;live.emplace(id,Entry{std::move(stored),b,std::move(mask),option,lazy});order.emplace(b,id);
          peakPending=std::max(peakPending,live.size());
          if(live.size()>cap){
            auto worst=std::prev(order.end());
            // Permanent deferral, not regeneration. The discarded subtree's bound remains in the global certificate.
            unresolved=std::min(unresolved,worst->first);
            live.erase(worst->second);order.erase(worst);++evicted;
          }'''
assert source.count(old)==2;source=source.replace(old,new)
old='''if(enough(U,t.b)){unresolved=std::min(unresolved,t.b);continue;}
          if(isGoal(nJobs,*t.p))'''
new='''if(enough(U,t.b)){unresolved=std::min(unresolved,t.b);continue;}
          if(t.lazy){t.p=directChild(t.p,t.option);++replayed;}
          if(isGoal(nJobs,*t.p))'''
assert source.count(old)==2;source=source.replace(old,new)
source=source.replace('<<epochs<<"\\n"','<<epochs<<","<<replayed<<","<<evicted<<"\\n"').replace('switches,epochs\\n','switches,epochs,replayed,evicted\\n')
assert source.count('<<replayed')==2
# Retain the exact v2 controller logic for modes >=3.
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
cpp=work/'memory.cpp';cpp.write_text(source);obj=work/'memory.o';exe=work/'memory'
log('Memory-adaptive experiment: generated isolated C++ build/memory-adaptive/memory.cpp; compiling.')
try:
 subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
 subprocess.run([link[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
except Exception as e:
 log('Memory-adaptive compile failed: '+repr(e)+'; see logs/memory-adaptive.log.');raise
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
names={'packed':3,'lazy':4,'cap1000':5,'cap4000':6,'stress16':7}
ref=[r for r in csv.DictReader((root/'results/validation-exact.csv').open()) if r['queue_capacity']=='100' and int(r['case'])<=10]
assert len(ref)==60
audit=[]
for name,mode in names.items():
 p=out/f'audit-{name}.csv';subprocess.run([str(exe),str(p),'original',str(mode),'50','audit'],cwd=build,check=True)
 rows=list(csv.DictReader(p.open()));assert len(rows)==len(ref)
 bad=[];checked=0
 for r,y in zip(rows,ref):
  assert all(r[k]==y[k] for k in ('case','stage','jobs'))
  assert abs(float(r['ids_cost'])-float(y['ids_cost']))<=1e-6*max(1,abs(float(y['ids_cost'])))
  if y['exact_complete']!='1':continue
  opt=float(y['exact_cost']);tol=1e-5*max(1,abs(opt));u=float(r['upper']);l=float(r['lower']);checked+=1
  if l>opt+tol or u<opt-tol or (r['certified']=='1' and u>1.05*opt+tol):bad.append(dict(row=r,opt=opt))
 audit.append(dict(mode=name,checks=checked,violations=bad,evicted=sum(int(x['evicted']) for x in rows),replayed=sum(int(x['replayed']) for x in rows)))
 (out/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
 log(f"Memory-adaptive audit {name}: {checked} exact checks, {len(bad)} violations, {audit[-1]['evicted']} deferred entries, {audit[-1]['replayed']} replays.")
 if bad:raise RuntimeError('Certificate audit failed; stopping comparisons')
# Sequential randomized paired blocks on the same core, with frozen v1 and v2 controls.
rng=random.Random(2026121523);results=[]
configs=['v1','v2','packed','lazy','cap1000','cap4000']
for rep in range(2):
 block=[(a,b,n) for a in ('original','wide') for b in (10,50) for n in configs];rng.shuffle(block)
 for arch,budget,name in block:
  tag=f'r{rep+1}-{arch}-{budget}-{name}';p=out/(tag+'.csv')
  if name=='v1':cmd=[str(root/'build/controlled-multiobjective/erasure'),str(p),arch,'0',str(budget)]
  elif name=='v2':cmd=[str(root/'build/adaptive-erasure/adaptive'),str(p),arch,'3',str(budget),'test']
  else:cmd=[str(exe),str(p),arch,str(names[name]),str(budget),'test']
  start=time.monotonic()
  with (out/(tag+'.log')).open('wb') as f:
   pid=os.fork()
   if pid==0:
    try:os.chdir(build);os.dup2(f.fileno(),1);os.dup2(f.fileno(),2);os.execv(cmd[0],cmd)
    finally:os._exit(127)
   _,status,usage=os.wait4(pid,0)
  rows=list(csv.DictReader(p.open())) if p.exists() else []
  row=dict(rep=rep+1,arch=arch,budget=budget,mode=name,exit=os.waitstatus_to_exitcode(status),stages=len(rows),wall_s=time.monotonic()-start,cpu_s=usage.ru_utime+usage.ru_stime,peak_rss_kib=usage.ru_maxrss,cert=sum(int(x['certified']) for x in rows),mean_cost_reduction_pct=100*st.mean(1-float(x['upper'])/float(x['ids_cost']) for x in rows) if rows else None,sum_search_s=sum(int(x['microseconds']) for x in rows)/1e6,evicted=sum(int(x.get('evicted',0)) for x in rows),replayed=sum(int(x.get('replayed',0)) for x in rows),peak_pending=max((int(x['peak_pending']) for x in rows),default=0))
  results.append(row);(out/'measurements.json').write_text(json.dumps(results,indent=2)+'\n')
  print(f'{len(results)}/48',row,flush=True)
  if row['exit']!=0 or len(rows)!=120:
   log('Memory-adaptive benchmark halted: '+repr(row));raise RuntimeError('incomplete run')
def pct(x,p):
 x=sorted(x);i=(len(x)-1)*p;j=int(i);return x[j]+(x[min(j+1,len(x)-1)]-x[j])*(i-j)
summary=[]
for budget in (10,50):
 for name in configs:
  reps=[]
  for rep in (1,2):
   parts=[m for m in results if m['rep']==rep and m['budget']==budget and m['mode']==name];assert len(parts)==2
   rows=[x for m in parts for x in csv.DictReader((out/f"r{rep}-{m['arch']}-{budget}-{name}.csv").open())];assert len(rows)==240
   # Check identical stage inputs and original IDS costs against matched v2.
   for arch in ('original','wide'):
    z=list(csv.DictReader((out/f'r{rep}-{arch}-{budget}-{name}.csv').open()));v=list(csv.DictReader((out/f'r{rep}-{arch}-{budget}-v2.csv').open()))
    assert all(all(x[k]==y[k] for k in ('case','stage','jobs','ids_cost')) for x,y in zip(z,v))
   gaps=[100*(float(x['upper'])/float(x['lower'])-1) for x in rows]
   times=[int(x['microseconds'])/1000 for x in rows]
   reps.append(dict(cert=sum(m['cert'] for m in parts),mean_reduction_pct=st.mean(m['mean_cost_reduction_pct'] for m in parts),median_gap_pct=st.median(gaps),p90_gap_pct=pct(gaps,.9),wall_s=sum(m['wall_s'] for m in parts),cpu_s=sum(m['cpu_s'] for m in parts),peak_rss_mib=max(m['peak_rss_kib'] for m in parts)/1024,p95_ms=pct(times,.95),overruns=sum(t>1.1*budget for t in times),evicted=sum(m['evicted'] for m in parts),replayed=sum(m['replayed'] for m in parts),peak_pending=max(m['peak_pending'] for m in parts)))
  row=dict(budget=budget,mode=name,**{k:st.median(r[k] for r in reps) for k in reps[0]},replicates=reps);summary.append(row)
(root/'results/processed/memory-adaptive-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
report=['## Memory-adaptive experiment completed','', '48 runs, 5,760 timed placement evaluations, 150 exact-reference checks across 30 known-optimum stages (five configurations, including 16-entry stress cap), no observed violations.','', '|Budget ms|Mode|Cert / 240|Mean reduction %|Median gap %|P90 gap %|Wall s|Peak RSS MiB|Evicted|','|---:|---|---:|---:|---:|---:|---:|---:|---:|']
for r in summary:report.append(f"|{r['budget']}|{r['mode']}|{r['cert']:g}|{r['mean_reduction_pct']:.3f}|{r['median_gap_pct']:.3f}|{r['p90_gap_pct']:.3f}|{r['wall_s']:.3f}|{r['peak_rss_mib']:.2f}|{r['evicted']:g}|")
report+=['','Interpretation: compare paired v1/v2, packed, lazy and capped ablations; no strict byte cap, no formal float proof, no independent holdout. Cap deferrals cannot be recovered and may prevent certificates. Record results before deciding whether to retain.']
(root/'results/processed/memory-adaptive-summary.md').write_text('\n'.join(report)+'\n')
log('\n'.join(report))
