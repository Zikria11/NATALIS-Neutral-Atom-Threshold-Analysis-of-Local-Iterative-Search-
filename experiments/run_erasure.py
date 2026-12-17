from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/erasure'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/validation-restored/cert_pilot.cpp').read_text()
# Threshold-conditioned domains: each option must pass a necessary bound.
code=r"""
        size_t inversionCalls=0,removed=0,proved=0,checks=0,skipped=0,inherited=0;
        using Mask=std::vector<std::vector<uint8_t>>;
        Mask initial;
        for(const auto& job:JOBS)initial.emplace_back(job.options.size(),1);
        const auto invert=[&](const N& p,float u,Mask& mask)->bool{
          struct Opt{float d,h;size_t id;};
          std::vector<std::vector<Opt>> dom;
          for(size_t j=p.level;j<JOBS.size();++j){
            std::vector<Opt> row;
            for(size_t id=0;id<JOBS[j].options.size();++id){
              if(!mask[j][id]){++inherited;continue;}
              const auto& o=JOBS[j].options[id];
              OPTION
              if(!std::isfinite(d)||d<0||!std::isfinite(o.lookaheadCost)||o.lookaheadCost<0)
                throw std::runtime_error("invalid inversion cost");
              row.push_back({float(d),o.lookaheadCost,id});
            }
            if(row.empty())return true;
            dom.push_back(std::move(row));
          }
          ++inversionCalls;
          bool changed=true;
          while(changed){
            changed=false;
            std::vector<float> md,mh;
            for(const auto& row:dom){
              float a=std::numeric_limits<float>::infinity(),b=a;
              for(auto o:row){a=std::min(a,o.d);b=std::min(b,o.h);}
              md.push_back(a);mh.push_back(b);
            }
            for(size_t j=0;j<dom.size();++j){
              // For a completion containing this option, use its own distance
              // and lookahead rather than independently optimistic minima.
              float otherD=0;
              for(size_t k=0;k<dom.size();++k)if(k!=j)otherD=std::max(otherD,md[k]);
              auto& row=dom[j];
              auto n=row.size();
              std::erase_if(row,[&](const Opt& o){
                ++checks;
                float look=p.lookaheadCost;
                for(size_t k=0;k<dom.size();++k)look+=k==j?o.h:mh[k];
                float D=std::max(otherD,o.d);
                const auto sum=[&](size_t bump){
                  float v=look;
                  for(size_t k=0;k<p.maxDistancesOfPlacedAtomsPerGroup.size();++k){
                    float d=p.maxDistancesOfPlacedAtomsPerGroup[k];
                    if(k==bump)d=std::max(d,D);
                    v+=std::sqrt(d);
                  }
                  if(bump==p.maxDistancesOfPlacedAtomsPerGroup.size())v+=std::sqrt(D);
                  return v;
                };
                float b=sum(p.maxDistancesOfPlacedAtomsPerGroup.size());
                for(size_t k=0;k<p.maxDistancesOfPlacedAtomsPerGroup.size();++k)b=std::min(b,sum(k));
                if(enough(u,b)){mask[p.level+j][o.id]=0;return true;}
                return false;
              });
              removed+=n-row.size();
              if(row.empty())return true;
              changed|=n!=row.size();
            }
          }
          return false;
        };
"""
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
    option=('if(p.consumedFreeSites.contains(o.sites[0])||p.consumedFreeSites.contains(o.sites[1]))continue; const float d=std::max(o.distance[0],o.distance[1]);' if typ=='GateNode' else 'if(!o.reuse&&p.consumedFreeSites.contains(o.site))continue; const float d=o.reuse?0.F:o.distance;')
    i=s.index('        std::function<void(Ptr,float,size_t)> visit=',s.index('using N='+typ+';'))
    s=s[:i]+code.replace('JOBS',jobs).replace('OPTION',option)+s[i:]
    i=s.index('          if(expansions>=budget)',i)
    s=s[:i]+"""          Mask mask=parentMask;
          if(useStrong && expansions<budget){
            const size_t before=removed;
            const bool empty=invert(*p,U,mask);
            if(empty||removed!=before){
              float threshold=float(20.0*double(U)/21.0);
              if(!enough(U,threshold))threshold=std::nextafter(threshold,std::numeric_limits<float>::infinity());
              unresolved=std::min(unresolved,threshold);
            }
            if(empty){++proved;return;}
          }
"""+s[i:]
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
    start=s.index('using N='+typ+';')
    end=s.index('        float L=',start)
    part=s[start:end]
    part=part.replace('std::function<void(Ptr,float,size_t)> visit=[&](Ptr p,float b,size_t pending){','std::function<void(Ptr,float,size_t,const Mask&)> visit=[&](Ptr p,float b,size_t pending,const Mask& parentMask){')
    part=part.replace('float cb=lower(*c); ++evaluated;', 'if(useStrong&&!mask[p->level][c->option]){++skipped;continue;} float cb=lower(*c); ++evaluated;')
    part=part.replace('pending+children.size()-k-1);','pending+children.size()-k-1,mask);')
    part=part.replace('visit(root,B,0);','visit(root,B,0,initial);')
    s=s[:start]+part+s[end:]
s=s.replace('<<peakPending<<","<<us<<','<<peakPending<<","<<us<<","<<inversionCalls<<","<<removed<<","<<proved<<","<<checks<<","<<skipped<<","<<inherited<<')
s=s.replace('peak_pending,microseconds\\n','peak_pending,microseconds,inversion_calls,options_removed,proved,option_checks,skipped_children,inherited_exclusions\\n')
assert s.count('<<inversionCalls')==2
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1]);libs=link_args[link_args.index('-o')+2:]
print('Compiling Almighty future erasure',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/erasure-cert.csv')],cwd=build,check=True)
print('Erasure run complete',flush=True)
