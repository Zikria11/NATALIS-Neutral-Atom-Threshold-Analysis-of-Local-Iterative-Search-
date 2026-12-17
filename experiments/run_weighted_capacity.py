from pathlib import Path
import csv,json,os,random,resource,shlex,statistics as st,subprocess,time,traceback,math
root=Path(__file__).resolve().parents[1];build=root/'build/baseline';work=root/'build/weighted-capacity';work.mkdir(exist_ok=True);out=root/'results/weighted-capacity';out.mkdir(exist_ok=False)
handoff=root/'docs/CONTINUE_IN_NEW_CHAT.md'
def record(s):
 print(s,flush=True)
 with handoff.open('a') as f:f.write('\n'+s+'\n')
# Extend the previous distinct-axis capacity relaxation by per-source-line capacity and threshold order statistics.
CAP=r"""
    const auto capacityRoot=[&]()->float{
      struct Move{unsigned a,b;float d;};
      std::vector<Move> moves;
      std::set<std::pair<unsigned,unsigned>> seen;
      std::array<std::set<unsigned>,256> lineA,lineB;
      std::set<unsigned> destA,destB;
      float look=0;
      for(const auto& job:JOBS){
        poll(true);
        float h=std::numeric_limits<float>::infinity();
        for(const auto& o:job.options){poll();h=std::min(h,o.lookaheadCost);}
        if(!std::isfinite(h)||h<0)return 0.F;
        look+=h;
        MAKE_MOVES
      }
      if(moves.empty()||destA.empty()||destB.empty())return 0.F;
      std::sort(moves.begin(),moves.end(),[](auto a,auto b){return a.d>b.d;});
      std::array<size_t,256> countA{},countB{};
      size_t distinctA=0,distinctB=0,maxLine=0,groups=0;
      double total=double(look);
      const auto ceildiv=[](size_t n,size_t d){return (n+d-1)/d;};
      for(auto m:moves){
        poll();
        if(!(m.d>0))break;
        if(!countA[m.a]++)++distinctA;
        if(!countB[m.b]++)++distinctB;
        // Per-line supports include every option of every mandatory atom on that line.
        maxLine=std::max({maxLine,ceildiv(countA[m.a],lineA[m.a].size()),ceildiv(countB[m.b],lineB[m.b].size())});
        size_t k=std::max({maxLine,ceildiv(distinctA,destA.size()),ceildiv(distinctB,destB.size())});
        while(groups<k){total+=double(std::sqrt(m.d));++groups;}
      }
      // At most MAXGROUPS actual groups. Downward allowance for nonnegative sequential float sums.
      const double margin=std::pow(1.0-double(std::numeric_limits<float>::epsilon()),double(MAXGROUPS)+2.0);
      return std::max(0.F,std::nextafter(float(total*margin),0.F));
    };
"""
GATE=r"""
        for(size_t a=0;a<2;++a){
          const auto s=job.currentSites[a];
          if(!seen.emplace(s[0],s[1]).second)return 0.F;
          float d=std::numeric_limits<float>::infinity();
          for(const auto& o:job.options){
            poll();d=std::min(d,o.distance[a]);
            destA.insert(o.sites[a][0]);destB.insert(o.sites[a][1]);
            lineA[s[0]].insert(o.sites[a][1]);lineB[s[1]].insert(o.sites[a][0]);
          }
          if(!std::isfinite(d)||d<0)return 0.F;
          moves.push_back({s[0],s[1],d});
        }
"""
ATOM=r"""
        bool reuse=false;
        for(const auto& o:job.options){poll();if(o.reuse){reuse=true;break;}}
        if(!reuse){
          const auto s=job.currentSite;
          if(!seen.emplace(s[0],s[1]).second)return 0.F;
          float d=std::numeric_limits<float>::infinity();
          for(const auto& o:job.options){
            poll();d=std::min(d,o.distance);
            destA.insert(o.site[0]);destB.insert(o.site[1]);
            lineA[s[0]].insert(o.site[1]);lineB[s[1]].insert(o.site[0]);
          }
          if(!std::isfinite(d)||d<0)return 0.F;
          moves.push_back({s[0],s[1],d});
        }
"""
def transform(s):
 for typ,jobs,body,maxg in [('GateNode','gateJobs',GATE,'2*gateJobs.size()'),('AtomNode','atomJobs',ATOM,'atomJobs.size()')]:
  a=s.index('    using N='+typ+';');b=s.index('  //===',s.index('        float L=global();',a));z=s[a:b]
  old='    const auto strong=';assert z.count(old)==1
  z=z.replace(old,CAP.replace('JOBS',jobs).replace('MAKE_MOVES',body).replace('MAXGROUPS',maxg)+old)
  old='try{poll(true);B=lower(*root);}catch(const BudgetExpired&){}';assert z.count(old)==1
  z=z.replace(old,old+'\n        if(mode==10){try{poll(true);B=std::max(B,capacityRoot());}catch(const BudgetExpired&){}}')
  s=s[:a]+z+s[b:]
 return s
def run():
 cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
 args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
 link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
 for name in ('audit','paper'):
  cpp=work/(name+'.cpp');cpp.write_text(transform((root/'build/deadline-guard'/(name+'.cpp')).read_text()));obj=work/(name+'.o');exe=work/name
  print('Compiling',name,flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 ref=[r for r in csv.DictReader((root/'results/validation-exact.csv').open()) if r['queue_capacity']=='100' and int(r['case'])<=10];assert len(ref)==60
 audit=[]
 for b in (1,10,50,200):
  p=out/f'audit-{b}.csv';subprocess.run([str(work/'audit'),str(p),'original','10',str(b),'audit'],cwd=build,check=True);rows=list(csv.DictReader(p.open()));assert len(rows)==60
  bad=[];checked=0
  for r,y in zip(rows,ref):
   assert all(r[k]==y[k] for k in ('case','stage','jobs'));assert abs(float(r['ids_cost'])-float(y['ids_cost']))<=1e-6*max(1,abs(float(y['ids_cost'])))
   if y['exact_complete']!='1':continue
   opt=float(y['exact_cost']);tol=1e-5*max(1,abs(opt));u=float(r['upper']);l=float(r['lower']);B=float(r['root_bound']);checked+=1
   if max(l,B)>opt+tol or u<opt-tol or (r['certified']=='1' and u>1.05*opt+tol):bad.append(dict(row=r,opt=opt))
  audit.append(dict(budget=b,checks=checked,violations=bad));(out/'audit.json').write_text(json.dumps(audit,indent=2)+'\n');record(f'Weighted capacity audit {b}ms: {checked} known optima, {len(bad)} violations.')
  if bad:raise RuntimeError('audit failed')
 # Development pilot, not holdout: reused matching circuits plus graph500. Native IDS mappings frozen.
 cs=['matching-24-1','matching-60-1','matching-120-1','matching-240-1','matching-480-1','graphstate-500'];tasks=[(c,b,m) for c in cs for b in (10,50) for m in (8,10)];random.Random(2026121530).shuffle(tasks)
 results=[]
 for c,b,m in tasks:
  tag=f'{c}-{b}-{m}';p=out/(tag+'.csv');exe=root/'build/deadline-guard/paper' if m==8 else work/'paper';inp=root/'benchmarks'/('v4-validation' if c.startswith('matching') else 'ids-paper')
  cmd=['/usr/bin/timeout','-k','10s','600s',str(exe),str(p),str(root/'benchmarks/ids-paper/architecture.json'),str(inp/(c+'.qasm')),str(m),str(b),'diagnostic']
  start=time.monotonic()
  with (out/(tag+'.log')).open('wb') as f:
   pid=os.fork()
   if pid==0:
    try:os.chdir(build);os.dup2(f.fileno(),1);os.dup2(f.fileno(),2);resource.setrlimit(resource.RLIMIT_AS,(2500*1024**2,2500*1024**2));os.execv(cmd[0],cmd)
    finally:os._exit(127)
   _,status,u=os.wait4(pid,0)
  rows=list(csv.DictReader(p.open())) if p.exists() else [];info=Path(str(p)+'.json');z=dict(circuit=c,budget=b,mode=m,exit=os.waitstatus_to_exitcode(status),wall_s=time.monotonic()-start,cpu_s=u.ru_utime+u.ru_stime,peak_rss_kib=u.ru_maxrss,stages=len(rows),compiler=json.loads(info.read_text()) if info.exists() else {})
  results.append(z);(out/'measurements.json').write_text(json.dumps(results,indent=2)+'\n');print(f'{len(results)}/24',z,flush=True)
  if z['exit'] or not z['compiler'].get('valid'):record('Weighted capacity failure preserved: '+repr(z))
 summary=[]
 for b in (10,50):
  pairs=[]
  for c in cs:
   a,d=[next(x for x in results if x['circuit']==c and x['budget']==b and x['mode']==m) for m in (8,10)]
   if any(x['exit'] or not x['compiler'].get('valid') for x in (a,d)):continue
   ar,dr=[list(csv.DictReader((out/f'{c}-{b}-{m}.csv').open())) for m in (8,10)]
   assert len(ar)==len(dr) and all(all(x[k]==y[k] for k in ('case','stage','jobs','ids_cost')) for x,y in zip(ar,dr));pairs.append((a,d,ar,dr))
  for i,m in enumerate((8,10)):
   z=[p[i] for p in pairs];rows=[r for p in pairs for r in p[2+i]];ts=sorted(int(r['microseconds'])/1000 for r in rows);gap=sorted(100*(float(r['upper'])/float(r['lower'])-1) if float(r['lower'])>0 else math.inf for r in rows)
   if not rows:continue
   p90=gap[math.ceil(.9*len(gap))-1];pos=[r for r in rows if float(r['ids_cost'])>0]
   s=dict(budget=b,mode=m,stages=len(rows),cert=sum(int(r['certified']) for r in rows),root_cert=sum(20*float(r['ids_cost'])<=21*float(r['root_bound']) for r in rows),mean_reduction_pct=st.mean(100*(1-float(r['upper'])/float(r['ids_cost'])) for r in pos),p90_gap_pct=p90 if math.isfinite(p90) else 'inf',p95_ms=ts[math.ceil(.95*len(ts))-1],overruns=sum(t>1.1*b for t in ts),search_s=sum(ts)/1000,wall_s=sum(x['wall_s'] for x in z),peak_rss_mib=max(x['peak_rss_kib'] for x in z)/1024)
   if m==10:
    s['root_stronger']=sum(float(y['root_bound'])>float(x['root_bound'])+1e-6 for p in pairs for x,y in zip(p[2],p[3]));s['root_weaker']=sum(float(y['root_bound'])+1e-6<float(x['root_bound']) for p in pairs for x,y in zip(p[2],p[3]))
   summary.append(s)
 (root/'results/processed/weighted-capacity-summary.json').write_text(json.dumps(summary,indent=2)+'\n');record('Weighted capacity pilot completed: '+json.dumps(summary)+'\nOne repetition, reused development circuits; no promotion or novelty claim without further evidence. Root-only relaxation, guard may interrupt extra pass; no changes to frozen v4.')
try:run()
except Exception:
 record('Weighted capacity experiment halted: '+traceback.format_exc());raise
