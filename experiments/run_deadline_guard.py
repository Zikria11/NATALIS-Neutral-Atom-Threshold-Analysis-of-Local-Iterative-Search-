from pathlib import Path
import csv,json,os,random,resource,shlex,statistics as st,subprocess,time,traceback,math,collections
root=Path(__file__).resolve().parents[1];build=root/'build/baseline';work=root/'build/deadline-guard';work.mkdir(exist_ok=True)
out=root/'results/deadline-guard';out.mkdir(exist_ok=False);handoff=root/'docs/CONTINUE_IN_NEW_CHAT.md'
def record(s):
 print(s,flush=True)
 with handoff.open('a') as f:f.write('\n'+s+'\n')
def transform(s):
 # Only edit the two instrumented search blocks, not the upstream IDS implementation.
 for jobs,typ in [('gateJobs','GateNode'),('atomJobs','AtomNode')]:
  a=s.index('    using N='+typ+';');b=s.index('  //===',s.index('        float L=global();',a))
  z=s[a:b]
  def sub(old,new,count=1):
   nonlocal z
   assert z.count(old)==count,(typ,old,z.count(old),count)
   z=z.replace(old,new)
  sub('    const auto strong=', '''    struct BudgetExpired{};
    auto stop=std::chrono::steady_clock::time_point::max();
    size_t ticks=0;
    auto poll=[&](bool force=false){
      if(mode>=8 && (force || (++ticks%64==0)) && std::chrono::steady_clock::now()>=stop)throw BudgetExpired{};
    };
    const auto strong=''')
  sub('        const auto deadline=began+std::chrono::milliseconds(budget);','        const auto deadline=began+std::chrono::milliseconds(budget);\n        stop=deadline;ticks=0;')
  sub(f'        for(const auto& o:{jobs}[j].options){{',f'        for(const auto& o:{jobs}[j].options){{\n          poll();')
  sub('for(size_t k=0;k<p.maxDistancesOfPlacedAtomsPerGroup.size();++k){','for(size_t k=0;k<p.maxDistancesOfPlacedAtomsPerGroup.size();++k){poll();',2)
  sub(f'for(size_t id=0;id<{jobs}[j].options.size();++id){{',f'for(size_t id=0;id<{jobs}[j].options.size();++id){{poll();')
  sub('for(auto o:row){a=std::min(a,o.d);b=std::min(b,o.h);}','for(auto o:row){poll();a=std::min(a,o.d);b=std::min(b,o.h);}')
  sub('++checks;','poll();++checks;')
  sub('for(size_t k=0;k<dom.size();++k)look+=k==j?o.h:mh[k];','for(size_t k=0;k<dom.size();++k){poll();look+=k==j?o.h:mh[k];}')
  sub('        float B=lower(*root);','        float B=cost(*root);\n        try{poll(true);B=lower(*root);}catch(const BudgetExpired&){}')
  sub('          Mask mask=*t.mask;','          try{\n          poll(true);\n          Mask mask=*t.mask;')
  sub('bool empty=invert(*t.p,U,mask);','bool empty=(mode==9 && nJobs>32)?false:invert(*t.p,U,mask);')
  old=f'''          for(auto& c:getNeighbors({jobs},t.p)){{
            if(!mask[t.p->level][c->option]){{++skipped;continue;}}
            float cb=std::max(t.b,lower(*c));++evaluated;
            children.emplace_back(cb,std::move(c));
          }}'''
  if typ=='GateNode':feasible='if(t.p->consumedFreeSites.contains(o.sites[0])||t.p->consumedFreeSites.contains(o.sites[1]))continue;'
  else:feasible='if(!o.reuse&&t.p->consumedFreeSites.contains(o.site))continue;'
  new=f'''          if(mode>=8){{
            const auto& opts={jobs}[t.p->level].options;
            for(size_t i=0;i<opts.size();++i){{
              poll(true);
              const auto& o=opts[i];{feasible}
              if(!mask[t.p->level][i]){{++skipped;continue;}}
              auto c=directChild(t.p,static_cast<uint16_t>(i));
              float cb=std::max(t.b,lower(*c));++evaluated;
              children.emplace_back(cb,std::move(c));
            }}
          }}else{{
{old}
          }}
          poll(true);'''
  sub(old,new)
  sub('for(auto k=children.rbegin();k!=children.rend();++k)push(std::move(k->second),k->first,shared);','''for(auto k=children.rbegin();k!=children.rend();++k){poll();push(std::move(k->second),k->first,shared);}
          }catch(const BudgetExpired&){
            // The entire partially expanded region remains covered by its original bound.
            unresolved=std::min(unresolved,t.b);break;
          }''')
  s=s[:a]+z+s[b:]
 return s
def run():
 cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
 args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
 link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
 for name,src in [('audit','build/memory-adaptive/memory.cpp'),('paper','build/ids-paper/v3.cpp')]:
  s=transform((root/src).read_text());cpp=work/(name+'.cpp');cpp.write_text(s);obj=work/(name+'.o');exe=work/name
  print('Compiling',name,flush=True)
  subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
  subprocess.run([link[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 ref=[r for r in csv.DictReader((root/'results/validation-exact.csv').open()) if r['queue_capacity']=='100' and int(r['case'])<=10];assert len(ref)==60
 audits=[]
 for mode in (8,9):
  for budget in (0,1,10,50):
   p=out/f'audit-{mode}-{budget}.csv';subprocess.run([str(work/'audit'),str(p),'original',str(mode),str(budget),'audit'],cwd=build,check=True)
   rows=list(csv.DictReader(p.open()));assert len(rows)==60
   bad=[];checked=0
   for r,y in zip(rows,ref):
    assert all(r[k]==y[k] for k in ('case','stage','jobs'))
    assert abs(float(r['ids_cost'])-float(y['ids_cost']))<=1e-6*max(1,abs(float(y['ids_cost'])))
    if y['exact_complete']!='1':continue
    opt=float(y['exact_cost']);tol=1e-5*max(1,abs(opt));u=float(r['upper']);l=float(r['lower']);checked+=1
    if l>opt+tol or u<opt-tol or (r['certified']=='1' and u>1.05*opt+tol):bad.append(dict(row=r,opt=opt))
   audits.append(dict(mode=mode,budget=budget,checks=checked,violations=bad))
   (out/'audit.json').write_text(json.dumps(audits,indent=2)+'\n')
   record(f'Deadline guard audit mode {mode}, {budget}ms: {checked} exact checks, {len(bad)} violations.')
   if bad:raise RuntimeError('audit failed')
 # Frozen IDS placements, no actual application in this phase. Two budgets, six circuits and three modes.
 circuits=['graphstate-60','graphstate-500','vqe_two_local-50','qaoa-50','wstate-500','qft-500']
 configs=[('v3',4),('guard',8),('guard_skip32',9)]
 tasks=[(c,b,n,m) for c in circuits for b in (10,50) for n,m in configs];random.Random(2026121527).shuffle(tasks)
 results=[];inp=root/'benchmarks/ids-paper'
 for c,b,n,m in tasks:
  tag=f'{c}-{b}-{n}';p=out/(tag+'.csv');exe=root/'build/ids-paper/v3' if m==4 else work/'paper'
  cmd=['/usr/bin/timeout','-k','10s','600s',str(exe),str(p),str(inp/'architecture.json'),str(inp/(c+'.qasm')),str(m),str(b),'diagnostic']
  began=time.monotonic()
  with (out/(tag+'.log')).open('wb') as f:
   pid=os.fork()
   if pid==0:
    try:
     os.chdir(build);os.dup2(f.fileno(),1);os.dup2(f.fileno(),2);resource.setrlimit(resource.RLIMIT_AS,(2500*1024**2,2500*1024**2));os.execv(cmd[0],cmd)
    finally:os._exit(127)
   _,status,usage=os.wait4(pid,0)
  rows=list(csv.DictReader(p.open())) if p.exists() else [];info=Path(str(p)+'.json')
  row=dict(circuit=c,budget=b,mode=n,exit=os.waitstatus_to_exitcode(status),wall_s=time.monotonic()-began,cpu_s=usage.ru_utime+usage.ru_stime,peak_rss_kib=usage.ru_maxrss,stages=len(rows),compiler=json.loads(info.read_text()) if info.exists() else {})
  results.append(row);(out/'measurements.json').write_text(json.dumps(results,indent=2)+'\n');print(f'{len(results)}/36',row,flush=True)
  if row['exit'] or not row['compiler'].get('valid'):record('Deadline guard run failed: '+repr(row))
 def percentile(x,p):
  x=sorted(x);i=(len(x)-1)*p;j=int(i);return x[j]+(x[min(j+1,len(x)-1)]-x[j])*(i-j) if math.isfinite(x[j]) and math.isfinite(x[min(j+1,len(x)-1)]) else x[j] if i==j else math.inf
 report=['## Deadline guard experiment completed','',f'{len(results)} runs attempted, {sum(x["exit"]==0 for x in results)} exited successfully.','', '|Budget|Variant|Matched stages|Cert|Mean reduction %|P90 gap %|P95 ms|Overruns >110%|Wall s|Peak RSS MiB|','|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|']
 summary=[]
 for b in (10,50):
  complete=[c for c in circuits if all(any(x['circuit']==c and x['budget']==b and x['mode']==n and x['exit']==0 for x in results) for n,_ in configs)]
  for n,_ in configs:
   rows=[];ms=[]
   for c in complete:
    z=list(csv.DictReader((out/f'{c}-{b}-{n}.csv').open()));v=list(csv.DictReader((out/f'{c}-{b}-v3.csv').open()))
    assert len(z)==len(v) and all(all(x[k]==y[k] for k in ('case','stage','jobs','ids_cost')) for x,y in zip(z,v)),(c,b,n)
    rows+=z;ms+=[x for x in results if x['circuit']==c and x['budget']==b and x['mode']==n]
   if not rows:continue
   t=[int(x['microseconds'])/1000 for x in rows]
   gap=[100*(float(x['upper'])/float(x['lower'])-1) if float(x['lower'])>0 else 0 if float(x['upper'])==0 else math.inf for x in rows]
   p=[100*(1-float(x['upper'])/float(x['ids_cost'])) for x in rows if float(x['ids_cost'])>0]
   r=dict(budget=b,mode=n,circuits=complete,stages=len(rows),cert=sum(int(x['certified']) for x in rows),mean_reduction_pct=st.mean(p),p90_gap_pct=percentile(gap,.9),p95_ms=percentile(t,.95),overruns=sum(v>1.1*b for v in t),wall_s=sum(x['wall_s'] for x in ms),peak_rss_mib=max(x['peak_rss_kib'] for x in ms)/1024)
   if math.isinf(r['p90_gap_pct']):r['p90_gap_pct']='inf'
   summary.append(r);report.append('|'+ '|'.join(str(round(r[k],4)) if isinstance(r[k],float) else str(r[k]) for k in ('budget','mode','stages','cert','mean_reduction_pct','p90_gap_pct','p95_ms','overruns','wall_s','peak_rss_mib'))+'|')
 report+=['','One repetition per cell, exploratory ablation; same original IDS placement inputs, no actual propagation, soft deadline, no strict memory bound. Root fallback and incomplete expansions can weaken certificates. Skip32 threshold chosen from observed degradation, not independently tuned. Exact checks only cover small known-optimum instances, not all large placements.']
 (root/'results/processed/deadline-guard-summary.json').write_text(json.dumps(summary,indent=2)+'\n');(root/'results/processed/deadline-guard-summary.md').write_text('\n'.join(report)+'\n');record('\n'.join(report))
try:run()
except Exception:
 record('Deadline guard experiment halted: '+traceback.format_exc());raise
