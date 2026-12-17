from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/transplant'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/validation-restored/cert_pilot.cpp').read_text()
# Combine feasible complete histories, retaining the prefix state and replaying
# only the other history's suffix. All transitions use the original compiler.
direct=(root/'build/selective/cert_pilot.cpp').read_text()
code=r"""
        Ptr best=node;
        size_t attempts=0,transplantSteps=0,feasible=0,transplantWins=0;
        const size_t transplantCap=budget/10;
        std::set<std::vector<uint16_t>> seen;
        const auto pathOf=[](Ptr p){
          std::vector<uint16_t> path;
          for(;p->parent;p=p->parent)path.push_back(p->option);
          std::reverse(path.begin(),path.end());return path;
        };
        const auto splice=[&](Ptr a,Ptr b,size_t cut){
          auto pa=pathOf(a),pb=pathOf(b);
          if(pa.size()!=nJobs||pb.size()!=nJobs)return;
          std::vector<uint16_t> child=pa;
          std::copy(pb.begin()+cut,pb.end(),child.begin()+cut);
          if(child==pa||child==pb||seen.contains(child))return;
          const size_t steps=nJobs-cut;
          if(steps>budget-expansions||steps>transplantCap-transplantSteps)return;
          seen.insert(child);++attempts;
          Ptr p=a;
          while(p->level>cut)p=p->parent;
          for(size_t j=cut;j<nJobs;++j){
            ++expansions;++transplantSteps;
            const auto& o=JOBS[j].options[child[j]];
            INVALID
            p=directChild(p,child[j]);
          }
          ++feasible;
          const float v=cost(*p);
          if(v<U){U=v;best=p;++improvements;++transplantWins;}
        };
        const auto transplant=[&](const Ptr& candidate){
          if(!useStrong||nJobs<2||transplantSteps>=transplantCap||expansions>=budget)return;
          Ptr incumbent=best;
          if(candidate==incumbent)return;
          const size_t cut=nJobs/2;
          splice(incumbent,candidate,cut);
          splice(candidate,incumbent,cut);
        };
"""
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
    d=direct.index('    const auto directChild=',direct.index('using N='+typ+';'))
    e=direct.index('    const auto strong=',d)
    i=s.index('    const auto strong=',s.index('using N='+typ+';'))
    s=s[:i]+direct[d:e]+s[i:]
    i=s.index('        std::function<void(Ptr,float,size_t)> visit=',i)
    invalid=('if(p->consumedFreeSites.contains(o.sites[0])||p->consumedFreeSites.contains(o.sites[1]))return;' if typ=='GateNode' else 'if(!o.reuse&&p->consumedFreeSites.contains(o.site))return;')
    s=s[:i]+code.replace('JOBS',jobs).replace('INVALID',invalid)+s[i:]
    old="""          if(enough(U,b)){unresolved=std::min(unresolved,b);return;}
          if(isGoal(nJobs,*p)){float v=cost(*p); if(v<U){U=v;++improvements;}return;}"""
    new="""          if(isGoal(nJobs,*p)){
            transplant(p);
            float v=cost(*p);if(v<U){U=v;best=p;++improvements;}
            return;
          }
          if(enough(U,b)){unresolved=std::min(unresolved,b);return;}"""
    k=s.index(old,i);s=s[:k]+s[k:].replace(old,new,1)
s=s.replace('<<peakPending<<","<<us<<','<<peakPending<<","<<us<<","<<attempts<<","<<transplantSteps<<","<<feasible<<","<<transplantWins<<')
s=s.replace('peak_pending,microseconds\\n','peak_pending,microseconds,transplant_attempts,transplant_steps,transplant_feasible,transplant_wins\\n')
assert s.count('<<transplantWins')==2
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1]);libs=link_args[link_args.index('-o')+2:]
print('Compiling Almighty future transplantation',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/transplant-cert.csv')],cwd=build,check=True)
print('Transplant run complete',flush=True)
