from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/frontier'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/validation-restored/cert_pilot.cpp').read_text()
# Bounded best-bound branch and bound with conservative accounting of evictions.
code=r"""
        struct Entry {float b; size_t serial; Ptr p;};
        auto cmp=[](const Entry& a,const Entry& b){return std::tie(a.b,a.serial)<std::tie(b.b,b.serial);};
        std::multiset<Entry,decltype(cmp)> frontier(cmp);
        constexpr size_t capacity=100;
        size_t serial=0;
        float B=lower(*root);
        frontier.insert({B,serial++,root});
        peakPending=1;
        while(!frontier.empty()){
          auto it=frontier.begin();
          if(enough(U,it->b)||expansions>=budget)break;
          Entry e=*it;frontier.erase(it);
          if(isGoal(nJobs,*e.p)){
            float v=cost(*e.p);if(v<U){U=v;++improvements;}
            continue;
          }
          ++expansions;
          for(auto& c:getNeighbors(JOBS,e.p)){
            float b=lower(*c);++evaluated;
            if(enough(U,b)){unresolved=std::min(unresolved,b);continue;}
            if(isGoal(nJobs,*c)){
              float v=cost(*c);if(v<U){U=v;++improvements;}
              continue;
            }
            frontier.insert({b,serial++,std::move(c)});
            if(frontier.size()>capacity){
              auto worst=std::prev(frontier.end());
              unresolved=std::min(unresolved,worst->b);
              frontier.erase(worst);
            }
            peakPending=std::max(peakPending,frontier.size());
          }
        }
        if(!frontier.empty())unresolved=std::min(unresolved,frontier.begin()->b);
        float L=std::min(U,unresolved);
"""
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
 i=s.index('        std::function<void(Ptr,float,size_t)> visit=',s.index('using N='+typ+';'))
 j=s.index('        auto us=',i)
 s=s[:i]+code.replace('JOBS',jobs)+s[j:]
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1]);libs=link_args[link_args.index('-o')+2:]
print('Compiling bounded best-bound comparator',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/frontier-cert.csv')],cwd=build,check=True)
print('Frontier run complete',flush=True)
