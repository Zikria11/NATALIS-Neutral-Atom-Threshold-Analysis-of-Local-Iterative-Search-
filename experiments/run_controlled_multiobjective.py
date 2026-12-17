from pathlib import Path
import csv, json, os, random, shlex, subprocess, time, resource, statistics
root=Path(__file__).resolve().parents[1];build=root/'build/baseline'
work=root/'build/controlled-multiobjective';work.mkdir(exist_ok=True)
out=root/'results/controlled-multiobjective';out.mkdir(exist_ok=False)
sources={'erasure':'focal-comparison/timed-erasure.cpp','sma':'sma-comparison/cert_pilot.cpp','smaplus':'smaplus-comparison/cert_pilot.cpp','beam':'beam-comparison/cert_pilot.cpp','focal':'focal-comparison/focal.cpp','dswa':'dswa-comparison/cert_pilot.cpp'}
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
for name,src in sources.items():
 s=(root/'build'/src).read_text();s=s.replace('static std::ofstream bs_csv;','static std::ofstream bs_csv;\nstatic int selected=0,limitMs=50;').replace('if(argc!=3)return 2;','if(argc!=5)return 2;\n  selected=std::stoi(argv[3]);limitMs=std::stoi(argv[4]);')
 if name=='erasure':old='for(size_t budget:{size_t(10),size_t(50)})';new='for(size_t budget:{size_t(limitMs)})'
 elif name in ('sma','smaplus'):old='for(size_t cap:{size_t(100),size_t(1000)})for(size_t millis:{size_t(10),size_t(50)})';new='for(size_t cap:{size_t(selected)})for(size_t millis:{size_t(limitMs)})'
 else:old='for(int mode:{0,1,2})for(size_t millis:{size_t(10),size_t(50)})';new='for(int mode:{selected})for(size_t millis:{size_t(limitMs)})'
 assert s.count(old)==2;s=s.replace(old,new)
 cpp=work/(name+'.cpp');cpp.write_text(s);obj=work/(name+'.o');exe=work/name
 print('Compiling',name,flush=True)
 subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
 subprocess.run([link[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
configs=[('erasure','erasure',0),('sma100','sma',100),('sma1000','sma',1000),('smaplus100','smaplus',100),('smaplus1000','smaplus',1000),('beam_stack','beam',0),('bulb','beam',1),('cabs','beam',2),('focal_astar','focal',0),('dps','focal',1),('ees','focal',2),('xdp','dswa',0),('xup','dswa',1),('dswa_angle','dswa',2)]
# Sequential, one pinned logical CPU, randomized block order, no competing benchmark processes launched by this script.
cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
rng=random.Random(2026121521);measurements=[]
for rep in range(3):
 block=[(a,b,c,arch,budget) for a,b,c in configs for arch in ('original','wide') for budget in (10,50)]
 rng.shuffle(block)
 for name,family,selector,arch,budget in block:
  tag=f'r{rep+1}-{arch}-{budget}-{name}';p=out/(tag+'.csv');log=out/(tag+'.log')
  began=time.monotonic()
  with log.open('wb') as f:
   pid=os.fork()
   if pid==0:
    try:
     os.chdir(build);os.dup2(f.fileno(),1);os.dup2(f.fileno(),2)
     os.execv(str(work/family),[str(work/family),str(p),arch,str(selector),str(budget)])
    finally:os._exit(127)
   _,status,usage=os.wait4(pid,0)
  elapsed=time.monotonic()-began
  rows=list(csv.DictReader(p.open())) if p.exists() else []
  row=dict(rep=rep+1,arch=arch,budget=budget,algorithm=name,exit=os.waitstatus_to_exitcode(status),stages=len(rows),wall_s=elapsed,cpu_s=usage.ru_utime+usage.ru_stime,peak_rss_kib=usage.ru_maxrss,cert=sum(int(x['certified']) for x in rows),mean_cost_reduction_pct=100*statistics.mean(1-float(x['upper'])/float(x['ids_cost']) for x in rows) if rows else None,sum_search_s=sum(int(x['microseconds']) for x in rows)/1e6)
  measurements.append(row);(out/'measurements.json').write_text(json.dumps(measurements,indent=2)+'\n')
  print(f'{len(measurements)}/168',row,flush=True)
print('Controlled multiobjective comparison complete',flush=True)
