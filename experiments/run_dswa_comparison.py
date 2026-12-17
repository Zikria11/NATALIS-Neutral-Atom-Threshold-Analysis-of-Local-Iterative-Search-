from pathlib import Path
import subprocess,shlex,os
root=Path(__file__).resolve().parents[1];build=root/'build/baseline';p=root/'build/dswa-comparison';p.mkdir(exist_ok=True)
s=(root/'build/heldout-erasure/cert_pilot.cpp').read_text()
code=r"""
    for(int mode:{0,1,2})for(size_t millis:{size_t(10),size_t(50)}){
      const auto began=std::chrono::steady_clock::now();
      const auto deadline=began+std::chrono::milliseconds(millis);
      constexpr double w=1.05;
      float U=original,closed=std::numeric_limits<float>::infinity();
      size_t exp=0,gen=0,peak=0;
      auto enough=[](float u,float l){return std::isfinite(u)&&20.0*double(u)<=21.0*double(l);};
      struct Region{double slope,weight,K;};
      std::vector<Region> regions;
      double x=1,y=0;
      auto extend=[&](double slope){
        if(mode!=2||(!regions.empty()&&slope<=regions.back().slope)||slope<=0)return;
        if(!std::isfinite(slope)){double weight=(w-y)/x;regions.push_back({slope,weight,1/w});return;}
        double lx=w/(slope+2*w-1),ly=slope*lx,ux=w/(slope+1),uy=slope*ux;
        double lo=1,hi=2*w-1;
        if(x>lx)lo=std::max(lo,(ly-y)/(x-lx));
        if(x>ux)hi=std::min(hi,(uy-y)/(x-ux));
        lo=std::min(lo,hi);
        double angle=std::atan(slope)/(std::acos(-1.0)/2);
        double weight=regions.empty()?std::clamp(w,lo,hi):lo+(hi-lo)*angle*angle*angle;
        double K=1/(y+weight*x);
        x=1/(K*(slope+weight));y=slope*x;
        regions.push_back({slope,weight,K});
      };
      auto priority=[&](double g,double h){
        if(mode==0)return (g+(2*w-1)*h+std::sqrt((g-h)*(g-h)+4*w*g*h))/(2*w);
        if(mode==1)return (g+h+std::sqrt((g+h)*(g+h)+4*w*(w-1)*h*h))/(2*w);
        if(g==0)return h;
        double slope=h>0?g/h:std::numeric_limits<double>::infinity();
        for(const auto& r:regions)if(slope<=r.slope)return r.K*(g+r.weight*h);
        return (g+w*h)/w;
      };
      struct Item{Ptr p;float f;double key;size_t seq;};
      auto cmp=[](const Item&a,const Item&b){return a.key==b.key?a.seq>b.seq:a.key>b.key;};
      std::vector<Item> open;size_t seq=0;
      auto push=[&](Ptr p,float f){
        if(enough(U,f)){closed=std::min(closed,f);return;}
        double g=cost(*p),h=std::max(0.,double(f)-g);
        open.push_back({std::move(p),f,priority(g,h),seq++});
        std::push_heap(open.begin(),open.end(),cmp);peak=std::max(peak,open.size());
      };
      push(root,strong(*root));
      while(!open.empty()&&open.size()<50000&&std::chrono::steady_clock::now()<deadline){
        std::pop_heap(open.begin(),open.end(),cmp);auto t=std::move(open.back());open.pop_back();
        if(enough(U,t.f)){closed=std::min(closed,t.f);continue;}
        if(isGoal(nJobs,*t.p)){U=std::min(U,cost(*t.p));continue;}
        ++exp;auto kids=getNeighbors(JOBS,t.p);gen+=kids.size();
        std::vector<float> bounds;double maxSlope=0;
        for(auto& c:kids){
          float f=std::max(t.f,strong(*c));bounds.push_back(f);
          double g=cost(*c),h=std::max(0.,double(f)-g);
          if(!enough(U,f)&&g>0)maxSlope=std::max(maxSlope,h>0?g/h:std::numeric_limits<double>::infinity());
        }
        extend(maxSlope);
        for(size_t k=0;k<kids.size();++k)push(std::move(kids[k]),bounds[k]);
      }
      for(const auto& t:open)closed=std::min(closed,t.f);
      float L=std::min(U,closed);
      auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
      bs_csv<<bs_case<<",STAGE,"<<nJobs<<","<<(mode==0?"XDP":mode==1?"XUP":"DSWA_angle")<<","<<millis<<","<<original<<","<<U<<","<<L<<","<<enough(U,L)<<","<<exp<<","<<gen<<","<<peak<<","<<regions.size()<<","<<us<<"\n"<<std::flush;
    }
"""
for typ,jobs,stage in [('GateNode','gateJobs','gate'),('AtomNode','atomJobs','storage')]:
    a=s.index('    for(bool useStrong:',s.index('using N='+typ+';'))
    b=s.index('  //===',a);end=s.rfind('  }',a,b)
    s=s[:a]+code.replace('JOBS',jobs).replace('STAGE',stage)+s[end:]
a=s.index('  bs_csv<<std::setprecision(10)<<"case,stage,');b=s.index('\n',a)
s=s[:a]+r'  bs_csv<<std::setprecision(10)<<"case,stage,jobs,algorithm,millis,ids_cost,upper,lower,certified,expansions,generated,peak_frontier,regions,microseconds\n";'+s[b:]
cpp=p/'cert_pilot.cpp';cpp.write_text(s);obj=p/'cert_pilot.o';exe=p/'cert_pilot'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link[link.index('-o')+2:]
print('Compiling DSWA angular policy and XDP/XUP',flush=True)
subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
for arch in ('original','wide'):
 print('Running',arch,flush=True)
 subprocess.run([str(exe),str(root/'results'/f'dswa-{arch}.csv'),arch],cwd=build,check=True)
print('DSWA comparison complete',flush=True)
