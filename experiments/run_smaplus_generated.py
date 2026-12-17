from pathlib import Path
import shlex,subprocess,os
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
p=root/'build/smaplus-comparison';p.mkdir(exist_ok=True)
s=(root/'build/heldout-erasure/cert_pilot.cpp').read_text()
direct=(root/'build/selective/cert_pilot.cpp').read_text()
s='#include <optional>\n#include <tuple>\n#include <set>\n'+s

code=r"""
    // SMA*+ tree adaptation: batch successors, separate expansion/culling queues.
    for(size_t cap:{size_t(100),size_t(1000)})for(size_t millis:{size_t(10),size_t(50)}){
      const auto began=std::chrono::steady_clock::now();
      const auto deadline=began+std::chrono::milliseconds(millis);
      const float inf=std::numeric_limits<float>::infinity();
      float U=original,closed=inf;
      auto enough=[](float u,float l){return std::isfinite(u)&&20.0*double(u)<=21.0*double(l);};
      struct Rec{Ptr state;size_t id,parent,option,children=0;float base;bool expanded=false;
        std::vector<std::pair<size_t,float>> forgotten;
        std::optional<std::tuple<float,long long,size_t>> openKey;
        std::optional<std::tuple<double,long long,size_t>> cullKey;};
      using OK=std::tuple<float,long long,size_t>;using CK=std::tuple<double,long long,size_t>;
      std::set<OK> open;std::set<CK> cull;
      std::unordered_map<size_t,std::unique_ptr<Rec>> live;
      size_t serial=1,exp=0,gen=0,evictions=0,replays=0,peak=1,peakSlots=0;
      auto clear=[&](Rec& q){
        if(q.openKey){open.erase(*q.openKey);q.openKey.reset();}
        if(q.cullKey){cull.erase(*q.cullKey);q.cullKey.reset();}
      };
      auto pending=[&](const Rec& q){
        if(!q.expanded)return q.base;
        float f=inf;for(const auto& x:q.forgotten)f=std::min(f,x.second);return f;
      };
      auto refresh=[&](Rec& q){
        clear(q);float f=pending(q);
        if(!std::isfinite(f))return;
        auto depth=static_cast<long long>(q.state->level);
        q.openKey=OK{f,-depth,q.id};open.insert(*q.openKey);
        if(q.id!=0&&!q.children){
          // Published depth-sensitive culling example, protecting best OPEN node.
          double score=double(f)/std::log(double(depth)+std::exp(1.0));
          q.cullKey=CK{score,-depth,q.id};cull.insert(*q.cullKey);
        }
      };
      auto reap=[&](size_t id){
        while(id!=0){
          auto& q=*live.at(id);
          if(q.children||std::isfinite(pending(q)))return;
          size_t parent=q.parent;clear(q);live.erase(id);
          auto& p=*live.at(parent);--p.children;refresh(p);id=parent;
        }
      };
      live.emplace(0,std::make_unique<Rec>(Rec{root,0,0,0,0,strong(*root)}));refresh(*live.at(0));
      while(!open.empty()&&std::chrono::steady_clock::now()<deadline){
        float fmin=std::get<0>(*open.begin());
        if(enough(U,std::min(fmin,closed)))break;
        size_t id=std::get<2>(*open.begin());auto& q=*live.at(id);
        if(enough(U,fmin)){closed=std::min(closed,fmin);break;}
        clear(q);
        std::vector<std::pair<size_t,float>> todo;
        if(q.expanded){todo=std::move(q.forgotten);q.forgotten.clear();replays+=todo.size();}
        else{
          for(size_t opt=0;opt<JOBS[q.state->level].options.size();++opt){
            const auto& o=JOBS[q.state->level].options[opt];
            INVALID
            todo.emplace_back(opt,q.base);
          }
          q.expanded=true;
        }
        ++exp;
        for(const auto& [opt,old]:todo){
          if(enough(U,old)){closed=std::min(closed,old);continue;}
          auto c=directChild(q.state,uint16_t(opt));++gen;
          float b=std::max(old,strong(*c));
          if(isGoal(nJobs,*c)){U=std::min(U,cost(*c));continue;}
          if(enough(U,b)){closed=std::min(closed,b);continue;}
          size_t child=serial++;
          live.emplace(child,std::make_unique<Rec>(Rec{std::move(c),child,id,opt,0,b}));
          ++q.children;refresh(*live.at(child));peak=std::max(peak,live.size());
        }
        refresh(q);reap(id);
        while(live.size()>cap){
          if(cull.empty())throw std::runtime_error("no cull candidate");
          auto it=cull.end();--it;
          size_t best=open.empty()?0:std::get<2>(*open.begin());
          if(std::get<2>(*it)==best){if(it==cull.begin())throw std::runtime_error("cannot protect best");--it;}
          size_t victim=std::get<2>(*it);
          auto& v=*live.at(victim);size_t parent=v.parent,opt=v.option;float f=pending(v);
          clear(v);live.erase(victim);++evictions;
          auto& p=*live.at(parent);--p.children;p.forgotten.emplace_back(opt,f);refresh(p);
        }
        size_t slots=0;for(auto& [k,v]:live)slots+=v->forgotten.size();
        peakSlots=std::max(peakSlots,slots);
      }
      float L=std::min(U,closed);if(!open.empty())L=std::min(L,std::get<0>(*open.begin()));
      auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
      bs_csv<<bs_case<<",STAGE,"<<nJobs<<",sma_plus_tree,"<<cap<<","<<millis<<","<<original<<","<<U<<","<<L<<","<<enough(U,L)<<","<<exp<<","<<gen<<","<<peak<<","<<peakSlots<<","<<evictions<<","<<replays<<",0,"<<us<<"\n"<<std::flush;
    }
"""
for typ,jobs,stage in [('GateNode','gateJobs','gate'),('AtomNode','atomJobs','storage')]:
    d=direct.index('    const auto directChild=',direct.index('using N='+typ+';'))
    e=direct.index('    const auto strong=',d)
    i=s.index('    const auto strong=',s.index('using N='+typ+';'))
    s=s[:i]+direct[d:e]+s[i:]
    a=s.index('    for(bool useStrong:',i)
    b=s.index('  //===',a)
    end=s.rfind('  }',a,b)
    invalid=('if(q.state->consumedFreeSites.contains(o.sites[0])||q.state->consumedFreeSites.contains(o.sites[1]))continue;' if typ=='GateNode' else 'if(!o.reuse&&q.state->consumedFreeSites.contains(o.site))continue;')
    s=s[:a]+code.replace('JOBS',jobs).replace('STAGE',stage).replace('INVALID',invalid)+s[end:]
a=s.index('  bs_csv<<std::setprecision(10)<<"case,stage,');b=s.index('\n',a)
s=s[:a]+r'  bs_csv<<std::setprecision(10)<<"case,stage,jobs,algorithm,cap,millis,ids_cost,upper,lower,certified,expansions,generated,peak_states,peak_slots,evictions,replays,steps,microseconds\n";'+s[b:]
cpp=p/'cert_pilot.cpp';cpp.write_text(s);obj=p/'cert_pilot.o';exe=p/'cert_pilot'
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
link_args=shlex.split(next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link_args[link_args.index('-o')+2:]
print('Compiling SMA+ tree comparator',flush=True)
subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
# Use a different CPU from the current linear comparison when available.
cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[min(1,len(cpus)-1)]})
for arch in ('original','wide'):
    print('Running',arch,flush=True)
    subprocess.run([str(exe),str(root/'results'/f'smaplus-{arch}.csv'),arch],cwd=build,check=True)
print('SMA+ tree comparison complete',flush=True)
