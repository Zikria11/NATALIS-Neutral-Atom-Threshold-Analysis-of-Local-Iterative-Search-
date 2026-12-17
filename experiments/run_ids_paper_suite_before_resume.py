from pathlib import Path
import json,csv,os,resource,shlex,subprocess,time,statistics as st,traceback
root=Path(__file__).resolve().parents[1];build=root/'build/baseline';work=root/'build/ids-paper';work.mkdir(exist_ok=True)
inputs=root/'benchmarks/ids-paper';out=root/'results/ids-paper';out.mkdir(exist_ok=False)
handoff=root/'docs/CONTINUE_IN_NEW_CHAT.md'
def record(s):
 print(s,flush=True)
 with handoff.open('a') as f:f.write('\n'+s+'\n')
def run():
 # Run benchmark generation as a distinct, isolated phase.
 subprocess.run([str(root/'envs/mqt-bench-2025/bin/python'),str(root/'experiments/generate_ids_paper_suite.py')],check=True)
 manifest=json.loads((inputs/'manifest.json').read_text());ready=[r for r in manifest['circuits'] if r['status']=='ready']
 record(f"IDS-paper circuit generation: {len(ready)}/25 ready; {sum(r['gate_count_match'] for r in ready)} match Table 1 CZ count, {sum(r['all_structure_match'] for r in ready)} match all three structural counts. Exact files/seeds not released in paper. Manifest benchmarks/ids-paper/manifest.json.")
 sources={'v1':'controlled-multiobjective/erasure.cpp','v2':'adaptive-erasure/adaptive.cpp','v3':'memory-adaptive/memory.cpp','smaplus':'controlled-multiobjective/smaplus.cpp','focal':'controlled-multiobjective/focal.cpp','beam':'controlled-multiobjective/beam.cpp'}
 cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
 args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
 link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
 for name,src in sources.items():
  s=(root/'build'/src).read_text()
  s='#include "na/zoned/Compiler.hpp"\n#include "qasm3/Importer.hpp"\n'+s
  # Freeze diagnostic placement tree; only v3 application variant changes downstream placements.
  if name=='v3':
   s=s.replace('static int mode=0,limitMs=50;','static int mode=0,limitMs=50;\nstatic bool applyBest=false;')
   marker='const float original=cost(*node);'
   assert s.count(marker)==2;s=s.replace(marker,marker+'\n    Ptr best=node;')
   old='if(v<U){U=v;++improvements;}'
   assert s.count(old)==2;s=s.replace(old,'if(v<U){U=v;best=t.p;++improvements;}')
   old='float L=global();'
   assert s.count(old)==2;s=s.replace(old,old+'\n        if(applyBest)node=best;')
  # For v3 native baseline skip diagnostic entirely; all others keep frozen IDS output.
  if name=='v3':
   old='// Baseline IDS incumbent; independent certificate and targeted DFS repair.\n  {'
   assert s.count(old)==2;s=s.replace(old,old[:-1]+'if(mode>=0){')
  start=s.index('int main(int argc,char** argv)')
  orig=s[start:]
  header=next(line for line in orig.splitlines() if 'bs_csv<<std::setprecision(10)' in line)
  which='mode' if name in ('v2','v3') else 'selected'
  setting=f'{which}=std::stoi(argv[4]);limitMs=std::stoi(argv[5]);'
  if name=='v3':setting+='applyBest=std::string(argv[6])=="apply";'
  main=r"""
int main(int argc,char** argv){
  if(argc!=7)return 2;
  SETTING
  bs_case=1;bs_csv.open(argv[1]);if(!bs_csv)return 3;
  HEADER
  nlohmann::json row;
  const auto began=std::chrono::steady_clock::now();
  try{
    auto arch=na::zoned::Architecture::fromJSONFile(argv[2]);
    auto circ=qasm3::Importer::importf(argv[3]);
    na::zoned::RoutingAwareCompiler::Config cfg;
    cfg.layoutSynthesizerConfig.placerConfig=na::zoned::HeuristicPlacer::Config::createForMethod(na::zoned::HeuristicPlacer::Config::Method::IDS);
    cfg.layoutSynthesizerConfig.placerConfig.queueCapacity=100;
    cfg.schedulerConfig.maxFillingFactor=0.9;
    cfg.layoutSynthesizerConfig.routerConfig.method=na::zoned::IndependentSetRouter::Config::Method::STRICT;
    cfg.logLevel=spdlog::level::warn;
    na::zoned::ASAPScheduler scheduler(arch,cfg.schedulerConfig);
    auto schedule=scheduler.schedule(circ);
    row["qubits"]=circ.getNqubits();
    size_t cnt=0,mx=0;
    for(const auto& layer:schedule.second){cnt+=layer.size();mx=std::max(mx,layer.size());}
    row["cz"]=cnt;row["layers"]=schedule.second.size();row["max_parallel"]=mx;
    na::zoned::RoutingAwareCompiler compiler(arch,cfg);
    auto code=compiler.compile(circ);
    auto valid=code.validate();
    row["valid"]=valid.first;
    row["statistics"]=compiler.getStatistics();
    std::ofstream trace(std::string(argv[1])+".naviz");trace<<code;
  }catch(const std::exception& e){row["valid"]=false;row["error"]=e.what();}
  row["wall_us"]=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
  std::ofstream report(std::string(argv[1])+".json");report<<row.dump(2)<<"\n";
  std::cerr<<row.dump()<<"\n";
  return row.value("valid",false)?0:4;
}
""".replace('SETTING',setting).replace('HEADER',header)
  s=s[:start]+main
  cpp=work/(name+'.cpp');cpp.write_text(s);obj=work/(name+'.o');exe=work/name
  print('Compiling',name,flush=True)
  subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
  subprocess.run([link[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 results=[]
 # First full published-size graphstate 60, then smaller original-suite cases for paired diagnostics.
 # Full Table 1 baseline and v3 application at 10ms; separate diagnostic block checks same IDS tree.
 configs=[('ids','v3',-1,0,'diagnostic'),('v3_apply10','v3',4,10,'apply')]
 first=['graphstate-60','graphstate-80','graphstate-100','vqe_two_local-50','qaoa-50','wstate-500','qft-500','qpeexact-500']
 order=sorted(ready,key=lambda x:(first.index(x['name']) if x['name'] in first else len(first),x['qubits'],x['name']))
 def execute(r,c):
  label,family,selector,budget,apply=c;tag=r['name']+'-'+label;p=out/(tag+'.csv')
  cmd=['/usr/bin/timeout','-k','10s','600s',str(work/family),str(p),str(inputs/'architecture.json'),str(inputs/(r['name']+'.qasm')),str(selector),str(budget),apply]
  start=time.monotonic()
  with (out/(tag+'.log')).open('wb') as f:
   pid=os.fork()
   if pid==0:
    try:
     os.chdir(build);os.dup2(f.fileno(),1);os.dup2(f.fileno(),2)
     resource.setrlimit(resource.RLIMIT_AS,(2500*1024**2,2500*1024**2))
     os.execv(cmd[0],cmd)
    finally:os._exit(127)
   _,status,usage=os.wait4(pid,0)
  rows=list(csv.DictReader(p.open())) if p.exists() else []
  report=Path(str(p)+'.json');info=json.loads(report.read_text()) if report.exists() else {}
  row=dict(circuit=r['name'],algorithm=label,exit=os.waitstatus_to_exitcode(status),wall_s=time.monotonic()-start,cpu_s=usage.ru_utime+usage.ru_stime,peak_rss_kib=usage.ru_maxrss,stage_rows=len(rows),cert=sum(int(x['certified']) for x in rows),mean_reduction_pct=100*st.mean(1-float(x['upper'])/float(x['ids_cost']) for x in rows) if rows else None,compiler=info)
  if rows:
   gaps=[100*(float(x['upper'])/float(x['lower'])-1) for x in rows if float(x['lower'])>0]
   row['median_gap_pct']=st.median(gaps) if gaps else None
  results.append(row);(out/'measurements.json').write_text(json.dumps(results,indent=2)+'\n')
  print(f'IDS paper run {len(results)}',row,flush=True)
  if row['exit']!=0:record(f"IDS paper failure/timeout: {tag}, exit {row['exit']}; log results/ids-paper/{tag}.log. Retained partial data, not counted as successful.")
  return row
 # Smoke test actual architecture & parser using published-size graphstate.
 assert order and order[0]['name']=='graphstate-60'
 base=execute(order[0],configs[0])
 if base['exit']!=0:raise RuntimeError('Original IDS graphstate-60 baseline failed: inspect parser/geometry before other runs')
 cand=execute(order[0],configs[1])
 if cand['exit']!=0:raise RuntimeError('V3 graphstate-60 actual placement application failed')
 record('IDS-paper graphstate-60 smoke test: native IDS and v3 application completed; actual compiler validation passed for both.')
 # Comparators on identical original-IDS placements for published graphstate60/100 and VQE50/QAOA50.
 diagnostic=[('v1','v1',0,10,'diagnostic'),('v2','v2',3,10,'diagnostic'),('v3','v3',4,10,'diagnostic'),('smaplus1000','smaplus',1000,10,'diagnostic'),('ees','focal',2,10,'diagnostic'),('cabs','beam',2,10,'diagnostic')]
 for r in order:
  if r['name']!='graphstate-60':
   for c in configs:execute(r,c)
  if r['name'] in {'graphstate-60','graphstate-100','vqe_two_local-50','qaoa-50'}:
   for c in diagnostic:execute(r,c)
 # Keep report honestly segregated (actual output vs diagnostics; partial failures included).
 lines=['## IDS-paper benchmark phase completed','',f'{len(results)} processes attempted; {sum(x["exit"]==0 for x in results)} completed successfully. See results/ids-paper/measurements.json and benchmarks/ids-paper/manifest.json.','', '|Circuit|Configuration|Exit|Wall s|RSS MiB|Stage rows|Cert|Mean reduction %|','|---|---|---:|---:|---:|---:|---:|---:|']
 for r in results:lines.append(f"|{r['circuit']}|{r['algorithm']}|{r['exit']}|{r['wall_s']:.3f}|{r['peak_rss_kib']/1024:.2f}|{r['stage_rows']}|{r['cert']}|{r['mean_reduction_pct'] if r['mean_reduction_pct'] is not None else 'NA'}|")
 lines+=['','Limitations: regenerated circuits, inferred QFT approximation and omitted final measurements, reconstructed geometry/AOD settings, 600s wall timeout and 2.5GiB virtual-address cap (not RSS cap), strict routing, local certificates only. Actual applied v3 stages differ from original IDS. Diagnostic configurations retain IDS mapping; compare stage rows only after matching inputs. No independent logical equivalence or calibrated rearrangement time measured yet.']
 (root/'results/processed/ids-paper-summary.md').write_text('\n'.join(lines)+'\n');record('\n'.join(lines))
try:run()
except Exception:
 record('IDS-paper experiment halted: '+traceback.format_exc());raise
