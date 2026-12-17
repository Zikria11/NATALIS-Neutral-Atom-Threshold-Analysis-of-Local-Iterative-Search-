from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/propagation'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/validation-restored/cert_pilot.cpp').read_text()
oldstart='      float look=p.lookaheadCost, D=0.F;'
oldend='      const auto sum=[&](size_t bump)->float{'
code=r"""
      // Mandatory-site propagation on remaining placement domains.
      // Reuse options consume no free site. Never reject a feasible completion.
      float look=p.lookaheadCost, D=0.F;
      constexpr size_t none=65536;
      struct Opt {size_t a,b; float d,h;};
      std::vector<std::vector<Opt>> dom;
      auto key=[](const auto& site){return size_t(site[0])*256+size_t(site[1]);};
      for(size_t j=p.level;j<JOBS.size();++j){
        std::vector<Opt> row;
        for(const auto& o:JOBS[j].options){
          MAKE_OPT
        }
        if(row.empty())return std::numeric_limits<float>::infinity();
        dom.push_back(std::move(row));
      }
      bool changed=true;
      while(changed){
        changed=false;
        std::unordered_map<size_t,size_t> owner;
        for(size_t j=0;j<dom.size();++j){
          auto& row=dom[j];
          for(size_t site:{row.front().a,row.front().b}){
            if(site==none)continue;
            bool mandatory=std::all_of(row.begin(),row.end(),[&](auto& o){return o.a==site||o.b==site;});
            if(!mandatory)continue;
            auto [it,ok]=owner.emplace(site,j);
            if(!ok && it->second!=j)return std::numeric_limits<float>::infinity();
          }
        }
        if(owner.empty())break;
        for(size_t j=0;j<dom.size();++j){
          auto& row=dom[j];
          auto conflict=[&](size_t site){auto it=owner.find(site);return it!=owner.end()&&it->second!=j;};
          auto sz=row.size();
          std::erase_if(row,[&](auto& o){return conflict(o.a)||conflict(o.b);});
          if(row.empty())return std::numeric_limits<float>::infinity();
          changed|=row.size()!=sz;
        }
      }
      for(auto& row:dom){
        float md=std::numeric_limits<float>::max(),mh=md;
        for(auto& o:row){
          if(!std::isfinite(o.d)||o.d<0||!std::isfinite(o.h)||o.h<0)throw std::runtime_error("invalid option cost");
          md=std::min(md,o.d);mh=std::min(mh,o.h);
        }
        D=std::max(D,md);look+=mh;
      }
"""
gate=r"""
          if(p.consumedFreeSites.contains(o.sites[0])||p.consumedFreeSites.contains(o.sites[1]))continue;
          row.push_back({key(o.sites[0]),key(o.sites[1]),std::max(o.distance[0],o.distance[1]),o.lookaheadCost});
"""
atom=r"""
          if(!o.reuse&&p.consumedFreeSites.contains(o.site))continue;
          row.push_back({o.reuse?none:key(o.site),none,o.reuse?0.F:o.distance,o.lookaheadCost});
"""
for jobs,opt in [('gateJobs',gate),('atomJobs',atom)]:
    i=s.index(oldstart)
    # distinguish the second occurrence by advancing after each replacement
    if jobs=='atomJobs': i=s.index(oldstart,s.index('using N=AtomNode;'))
    j=s.index(oldend,i)
    assert jobs in s[i:j]
    s=s[:i]+code.replace('JOBS',jobs).replace('MAKE_OPT',opt)+s[j:]
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1])
libs=link_args[link_args.index('-o')+2:]
print('Compiling propagation prototype',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
print('Linking propagation prototype',flush=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/propagation-cert.csv')],cwd=build,check=True)
print('Propagation run complete',flush=True)
