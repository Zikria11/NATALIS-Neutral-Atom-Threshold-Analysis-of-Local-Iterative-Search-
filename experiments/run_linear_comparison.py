from pathlib import Path
import shlex,subprocess,os
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
p=root/'build/linear-comparison';p.mkdir(exist_ok=True)
s=(root/'build/heldout-erasure/cert_pilot.cpp').read_text()
# Replace the erasure diagnostic loop, preserving exact same IDS stage inputs.
code=r"""
    for(double w:{1.0,1.05,2.0})for(size_t budget:{size_t(100),size_t(1000)}){
      const auto began=std::chrono::steady_clock::now();
      const float inf=std::numeric_limits<float>::infinity();
      float U=original,L=strong(*root);
      size_t expansions=0,generated=0,peak=1,rounds=0;
      bool aborted=false;
      auto enough=[](float u,float l){return std::isfinite(u)&&20.0*double(u)<=21.0*double(l);};
      auto priority=[&](const N& p,float b){double g=cost(p);return g+w*(double(b)-g);};
      if(w!=2.0){
        // IDA*: weighted ordering/contour for w>1; admissible bound tracked independently.
        double threshold=priority(*root,L);
        while(!enough(U,L)&&!aborted){
          ++rounds;
          double next=std::numeric_limits<double>::infinity();
          float cut=inf;
          std::function<void(Ptr,float,size_t)> dfs=[&](Ptr p,float b,size_t pending){
            peak=std::max(peak,pending+1);
            if(aborted)return;
            if(enough(U,b)){cut=std::min(cut,b);return;}
            double f=priority(*p,b);
            if(f>threshold){next=std::min(next,f);cut=std::min(cut,b);return;}
            if(isGoal(nJobs,*p)){U=std::min(U,cost(*p));return;}
            if(expansions>=budget){aborted=true;return;}
            ++expansions;
            auto kids=getNeighbors(JOBS,p);generated+=kids.size();
            peak=std::max(peak,pending+kids.size()+1);
            for(size_t k=0;k<kids.size()&&!aborted;++k){
              float cb=std::max(b,strong(*kids[k]));
              dfs(std::move(kids[k]),cb,pending+kids.size()-k);
            }
          };
          dfs(root,strong(*root),0);
          if(aborted)break;
          L=std::max(L,std::min(U,cut));
          if(!std::isfinite(next)||enough(U,L))break;
          threshold=next;
        }
      }else{
        // RBFS: use backed-up admissible values and the next-best alternative.
        std::function<float(Ptr,float,float,size_t)> rbfs=[&](Ptr p,float b,float limit,size_t pending)->float{
          peak=std::max(peak,pending+1);
          if(enough(U,b)||b>limit)return b;
          if(isGoal(nJobs,*p)){U=std::min(U,cost(*p));return inf;}
          if(expansions>=budget){aborted=true;return b;}
          ++expansions;
          std::vector<std::pair<float,Ptr>> kids;
          for(auto& c:getNeighbors(JOBS,p)){float cb=std::max(b,strong(*c));kids.emplace_back(cb,std::move(c));++generated;}
          peak=std::max(peak,pending+kids.size()+1);
          if(kids.empty())return inf;
          while(true){
            std::stable_sort(kids.begin(),kids.end(),[](const auto&a,const auto&b){return a.first<b.first;});
            float best=kids[0].first;
            if(!std::isfinite(best)||enough(U,best)||best>limit||aborted)return best;
            float alt=kids.size()>1?kids[1].first:inf;
            kids[0].first=rbfs(kids[0].second,best,std::min(limit,alt),pending+kids.size());
          }
        };
        L=std::min(U,rbfs(root,L,inf,0));
      }
      auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
      bs_csv<<bs_case<<",STAGE,"<<nJobs<<","<<(w==1.0?"IDA":w==1.05?"weighted_IDA":"RBFS")<<","<<budget<<","<<original<<","<<U<<","<<L<<","<<enough(U,L)<<","<<expansions<<","<<generated<<","<<peak<<","<<rounds<<","<<us<<"\n"<<std::flush;
    }
"""
for typ,jobs,stage in [('GateNode','gateJobs','gate'),('AtomNode','atomJobs','storage')]:
    a=s.index('    for(bool useStrong:',s.index('using N='+typ+';'))
    b=s.index('  //===',a)
    # preserve outer block close, replace inner loops
    end=s.rfind('  }',a,b)
    s=s[:a]+code.replace('JOBS',jobs).replace('STAGE',stage)+s[end:]
a=s.index('  bs_csv<<std::setprecision(10)<<"case,stage,')
b=s.index('\n',a)
s=s[:a]+r'  bs_csv<<std::setprecision(10)<<"case,stage,jobs,algorithm,budget,ids_cost,upper,lower,certified,expansions,generated,peak_pending,rounds,microseconds\n";'+s[b:]
cpp=p/'cert_pilot.cpp';cpp.write_text(s);obj=p/'cert_pilot.o';exe=p/'cert_pilot'
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
link_args=shlex.split(next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link_args[link_args.index('-o')+2:]
print('Compiling linear-space comparators',flush=True)
subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
for arch in ('original','wide'):
    print('Running',arch,flush=True)
    subprocess.run([str(exe),str(root/'results'/f'linear-{arch}.csv'),arch],cwd=build,check=True)
print('Linear comparison complete',flush=True)
