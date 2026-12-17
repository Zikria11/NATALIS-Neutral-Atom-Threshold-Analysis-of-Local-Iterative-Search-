from pathlib import Path
import csv,json,math,os,random,shlex,statistics,subprocess,time
root=Path(__file__).resolve().parents[1];build=root/'build/baseline';work=root/'build/adaptive-erasure';work.mkdir(exist_ok=True)
out=root/'results/adaptive-erasure';out.mkdir(exist_ok=False)
source=(root/'build/focal-comparison/timed-erasure.cpp').read_text()
source=source.replace('static std::ofstream bs_csv;','static std::ofstream bs_csv;\nstatic int mode=0,limitMs=50;')
source=source.replace('if(argc!=3)return 2;','if(argc!=6)return 2;\n  mode=std::stoi(argv[3]);limitMs=std::stoi(argv[4]);bool audit=std::string(argv[5])=="audit";')
source=source.replace('for(size_t budget:{size_t(10),size_t(50)})','for(size_t budget:{size_t(limitMs)})')
source=source.replace('std::mt19937 rng(2026121519);','std::mt19937 rng(audit?2026121502:2026121519);')
source=source.replace('for(size_t n: {size_t(6),size_t(10),size_t(14),size_t(18),size_t(24)})','for(size_t n: (audit?std::vector<size_t>{4,6}:std::vector<size_t>{6,10,14,18,24}))').replace('rep<4','rep<(audit?5:4)')
code=r"""
        struct Entry{Ptr p;float b;std::shared_ptr<const Mask> mask;};
        std::map<size_t,Entry> live;
        std::set<std::pair<float,size_t>> order;
        size_t serial=0,proofSteps=0,diveSteps=0,switches=0,epochs=0;
        const float inf=std::numeric_limits<float>::infinity();
        auto push=[&](Ptr p,float b,std::shared_ptr<const Mask> mask){
          if(enough(U,b)){unresolved=std::min(unresolved,b);return;}
          size_t id=serial++;live.emplace(id,Entry{std::move(p),b,std::move(mask)});order.emplace(b,id);
          peakPending=std::max(peakPending,live.size());
        };
        auto global=[&](){return std::min(U,std::min(unresolved,order.empty()?inf:order.begin()->first));};
        float B=lower(*root);
        push(root,B,std::make_shared<const Mask>(initial));
        bool proof=(mode==1);
        size_t epSteps=0;
        float lastU=U,lastL=global();
        auto epochStart=std::chrono::steady_clock::now();
        double score[2]={0,0};size_t samples[2]={0,0};
        while(!live.empty()&&!enough(U,global())&&std::chrono::steady_clock::now()<deadline&&live.size()<50000){
          auto now=std::chrono::steady_clock::now();
          if(epSteps>=8||now-epochStart>=std::chrono::microseconds(500)){
            double elapsed=std::max(1.,double(std::chrono::duration_cast<std::chrono::microseconds>(now-epochStart).count()));
            float l=global();
            double gain=std::log(std::max(1e-30,double(lastU))/std::max(1e-30,double(U)))+
              std::log(std::max(1e-30,double(l))/std::max(1e-30,double(lastL)));
            size_t arm=proof?1:0;
            double rate=std::max(0.,gain)/elapsed;
            score[arm]=samples[arm]?0.5*score[arm]+0.5*rate:rate;++samples[arm];++epochs;
            bool next=proof;
            if(mode==0)next=false;
            else if(mode==1)next=true;
            else if(mode==2)next=!proof;
            else if(epochs%4==0)next=false;
            else if(epochs%4==1)next=true;
            else if(samples[0]==0)next=false;
            else if(samples[1]==0)next=true;
            else next=score[1]>=score[0];
            if(next!=proof)++switches;
            proof=next;epSteps=0;lastU=U;lastL=l;epochStart=now;
          }
          size_t id=proof?order.begin()->second:live.rbegin()->first;
          auto it=live.find(id);Entry t=std::move(it->second);live.erase(it);order.erase({t.b,id});
          ++epSteps;if(proof)++proofSteps;else ++diveSteps;
          if(enough(U,t.b)){unresolved=std::min(unresolved,t.b);continue;}
          if(isGoal(nJobs,*t.p)){float v=cost(*t.p);if(v<U){U=v;++improvements;}continue;}
          Mask mask=*t.mask;
          size_t before=removed;
          bool empty=invert(*t.p,U,mask);
          if(empty||removed!=before){
            float threshold=float(20.0*double(U)/21.0);
            if(!enough(U,threshold))threshold=std::nextafter(threshold,inf);
            unresolved=std::min(unresolved,threshold);
          }
          if(empty){++proved;continue;}
          if(std::chrono::steady_clock::now()>=deadline){unresolved=std::min(unresolved,t.b);break;}
          ++expansions;
          std::vector<std::pair<float,Ptr>> children;
          for(auto& c:getNeighbors(JOBS,t.p)){
            if(!mask[t.p->level][c->option]){++skipped;continue;}
            float cb=std::max(t.b,lower(*c));++evaluated;
            children.emplace_back(cb,std::move(c));
          }
          std::stable_sort(children.begin(),children.end(),[](const auto& a,const auto& b){return a.first<b.first;});
          auto shared=std::make_shared<const Mask>(std::move(mask));
          // Reverse insertion preserves low-bound-first depth-first traversal in dive mode.
          for(auto k=children.rbegin();k!=children.rend();++k)push(std::move(k->second),k->first,shared);
        }
        float L=global();
"""
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
 a=source.index('        std::function<void(Ptr,float,size_t,const Mask&)> visit=',source.index('using N='+typ+';'))
 b=source.index('        auto us=',a)
 source=source[:a]+code.replace('JOBS',jobs)+source[b:]
source=source.replace('<<inherited<<"\\n"','<<inherited<<","<<proofSteps<<","<<diveSteps<<","<<switches<<","<<epochs<<"\\n"').replace('skipped_children,inherited_exclusions\\n','skipped_children,inherited_exclusions,proof_steps,dive_steps,switches,epochs\\n')
assert source.count('<<proofSteps')==2
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
cpp=work/'adaptive.cpp';cpp.write_text(source);obj=work/'adaptive.o';exe=work/'adaptive'
print('Waiting for existing controlled benchmark process to exit before compilation/run',flush=True)
existing=436870
while True:
 try:
  command=Path(f'/proc/{existing}/cmdline').read_bytes()
  if b'run_controlled_multiobjective.py' not in command:break
 except FileNotFoundError:break
 time.sleep(3)
print('Compiling adaptive frontier',flush=True)
subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
names=['dive','proof','fixed_alternation','adaptive']
ref=[r for r in csv.DictReader((root/'results/validation-exact.csv').open()) if r['queue_capacity']=='100' and int(r['case'])<=10]
assert len(ref)==60
audit=[]
for mode,name in enumerate(names):
 p=out/f'audit-{name}.csv'
 subprocess.run([str(exe),str(p),'original',str(mode),'50','audit'],cwd=build,check=True)
 rows=list(csv.DictReader(p.open()));assert len(rows)==len(ref)
 bad=[];checked=0
 for r,y in zip(rows,ref):
  assert all(r[k]==y[k] for k in ('case','stage','jobs'))
  assert abs(float(r['ids_cost'])-float(y['ids_cost']))<=1e-6*max(1,abs(float(y['ids_cost'])))
  if y['exact_complete']!='1':continue
  opt=float(y['exact_cost']);tol=1e-5*max(1,abs(opt));u=float(r['upper']);l=float(r['lower']);checked+=1
  if l>opt+tol or u<opt-tol or (r['certified']=='1' and u>1.05*opt+tol):bad.append(dict(row=r,opt=opt))
 audit.append(dict(mode=name,checks=checked,violations=bad))
 print('audit',name,checked,len(bad),flush=True)
(out/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
if any(x['violations'] for x in audit):raise RuntimeError('Certificate audit failed; stopping comparisons')
# Paired randomized blocks, reference frozen original implementation on same machine.
rng=random.Random(2026121522);results=[]
for rep in range(2):
 block=[(a,b,name) for a in ('original','wide') for b in (10,50) for name in ['original_erasure',*names]];rng.shuffle(block)
 for arch,budget,name in block:
  tag=f'r{rep+1}-{arch}-{budget}-{name}';p=out/(tag+'.csv')
  if name=='original_erasure':
   old=root/'build/controlled-multiobjective/erasure';cmd=[str(old),str(p),arch,'0',str(budget)]
  else:cmd=[str(exe),str(p),arch,str(names.index(name)),str(budget),'test']
  start=time.monotonic()
  with (out/(tag+'.log')).open('wb') as f:
   pid=os.fork()
   if pid==0:
    try:os.chdir(build);os.dup2(f.fileno(),1);os.dup2(f.fileno(),2);os.execv(cmd[0],cmd)
    finally:os._exit(127)
   _,status,usage=os.wait4(pid,0)
  rows=list(csv.DictReader(p.open())) if p.exists() else []
  row=dict(rep=rep+1,arch=arch,budget=budget,mode=name,exit=os.waitstatus_to_exitcode(status),stages=len(rows),wall_s=time.monotonic()-start,cpu_s=usage.ru_utime+usage.ru_stime,peak_rss_kib=usage.ru_maxrss,cert=sum(int(x['certified']) for x in rows),mean_cost_reduction_pct=100*statistics.mean(1-float(x['upper'])/float(x['ids_cost']) for x in rows) if rows else None,median_gap_pct=statistics.median(100*(float(x['upper'])/float(x['lower'])-1) for x in rows) if rows else None,sum_search_s=sum(int(x['microseconds']) for x in rows)/1e6,switches=sum(int(x.get('switches',0)) for x in rows))
  results.append(row);(out/'measurements.json').write_text(json.dumps(results,indent=2)+'\n')
  print(f'{len(results)}/40',row,flush=True)
  if row['exit']!=0 or len(rows)!=120:raise RuntimeError('incomplete run')
print('Adaptive comparison complete',flush=True)
