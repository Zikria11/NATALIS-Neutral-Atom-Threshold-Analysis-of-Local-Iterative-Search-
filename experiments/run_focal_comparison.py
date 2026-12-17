from pathlib import Path
import shlex,subprocess,os
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
p=root/'build/focal-comparison';p.mkdir(exist_ok=True)
s=(root/'build/heldout-erasure/cert_pilot.cpp').read_text()
code=r"""
    // Focal, dynamic potential and explicit estimation selection.
    for(int mode:{0,1,2})for(size_t millis:{size_t(10),size_t(50)}){
      const auto began=std::chrono::steady_clock::now();
      const auto deadline=began+std::chrono::milliseconds(millis);
      float U=original,closed=std::numeric_limits<float>::infinity();
      size_t exp=0,gen=0,peak=0;
      auto enough=[](float u,float l){return std::isfinite(u)&&20.0*double(u)<=21.0*double(l);};
      struct Item{Ptr p;float f,g;double estimate;size_t d;};
      std::vector<Item> open;
      auto push=[&](Ptr p,float f){
        if(enough(U,f)){closed=std::min(closed,f);return;}
        float g=cost(*p);
        // Upstream heuristic is an ordering estimate, never a certificate.
        double estimate=std::max(double(f),double(g)+getHeuristic(JOBS,deepeningFactor,deepeningValue,scaleFactors,*p));
        size_t d=nJobs-p->level;
        open.push_back({std::move(p),f,g,estimate,d});peak=std::max(peak,open.size());
      };
      push(root,strong(*root));
      while(!open.empty()&&open.size()<50000&&std::chrono::steady_clock::now()<deadline){
        size_t bf=0,bhat=0;
        for(size_t k=1;k<open.size();++k){
          if(open[k].f<open[bf].f)bf=k;
          if(open[k].estimate<open[bhat].estimate)bhat=k;
        }
        if(enough(U,open[bf].f))break;
        const double cutoff=1.05*double(open[bf].f);
        size_t selected=bf;
        if(mode==2){
          size_t bd=bhat;const double estimatedCutoff=1.05*open[bhat].estimate;
          for(size_t k=0;k<open.size();++k)if(open[k].estimate<=estimatedCutoff&&
            (open[k].d<open[bd].d||(open[k].d==open[bd].d&&open[k].estimate<open[bd].estimate)))bd=k;
          if(open[bd].estimate<=cutoff)selected=bd;
          else if(open[bhat].estimate<=cutoff)selected=bhat;
        }else{
          auto potential=[&](const Item& x){double h=double(x.f)-x.g;return h>0?(cutoff-x.g)/h:std::numeric_limits<double>::infinity();};
          for(size_t k=0;k<open.size();++k)if(open[k].f<=cutoff){
            if(mode==0?(open[k].d<open[selected].d||(open[k].d==open[selected].d&&open[k].f<open[selected].f)):
              (potential(open[k])>potential(open[selected])||(potential(open[k])==potential(open[selected])&&open[k].d<open[selected].d)))selected=k;
          }
        }
        auto t=std::move(open[selected]);if(selected+1!=open.size())open[selected]=std::move(open.back());open.pop_back();
        if(enough(U,t.f)){closed=std::min(closed,t.f);continue;}
        if(isGoal(nJobs,*t.p)){U=std::min(U,cost(*t.p));continue;}
        ++exp;auto kids=getNeighbors(JOBS,t.p);gen+=kids.size();
        for(auto& c:kids){float f=std::max(t.f,strong(*c));push(std::move(c),f);}
      }
      for(const auto& t:open)closed=std::min(closed,t.f);
      float L=std::min(U,closed);
      auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
      bs_csv<<bs_case<<",STAGE,"<<nJobs<<","<<(mode==0?"focal_astar":mode==1?"dps_scan":"ees_native_estimate")<<","<<millis<<","<<original<<","<<U<<","<<L<<","<<enough(U,L)<<","<<exp<<","<<gen<<","<<peak<<","<<us<<"\n"<<std::flush;
    }
"""
for typ,jobs,stage in [('GateNode','gateJobs','gate'),('AtomNode','atomJobs','storage')]:
    a=s.index('    for(bool useStrong:',s.index('using N='+typ+';'))
    b=s.index('  //===',a);end=s.rfind('  }',a,b)
    s=s[:a]+code.replace('JOBS',jobs).replace('STAGE',stage)+s[end:]
a=s.index('  bs_csv<<std::setprecision(10)<<"case,stage,');b=s.index('\n',a)
s=s[:a]+r'  bs_csv<<std::setprecision(10)<<"case,stage,jobs,algorithm,millis,ids_cost,upper,lower,certified,expansions,generated,peak_frontier,microseconds\n";'+s[b:]
# Match the time budgets in an otherwise unchanged erasure implementation.
e=(root/'build/heldout-erasure/cert_pilot.cpp').read_text()
e=e.replace('for(size_t budget:{size_t(0),size_t(100),size_t(1000)})','for(size_t budget:{size_t(10),size_t(50)})')
e=e.replace('        const auto lower=', '        const auto deadline=began+std::chrono::milliseconds(budget);\n        const auto lower=')
e=e.replace('expansions<budget','std::chrono::steady_clock::now()<deadline').replace('expansions>=budget','std::chrono::steady_clock::now()>=deadline')
assert e.count('const auto deadline=')==2
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
link_args=shlex.split(next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link_args[link_args.index('-o')+2:]
for name,source in [('focal',s),('timed-erasure',e)]:
    cpp=p/(name+'.cpp');cpp.write_text(source);obj=p/(name+'.o');exe=p/name
    print('Compiling',name,flush=True)
    subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
    subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[min(2,len(cpus)-1)]})
for arch in ('original','wide'):
    for name in ('focal','timed-erasure'):
        print('Running',arch,name,flush=True)
        subprocess.run([str(p/name),str(root/'results'/f'{name}-{arch}.csv'),arch],cwd=build,check=True)
print('Focal comparison complete',flush=True)
