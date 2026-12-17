from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/almighty'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/validation-restored/cert_pilot.cpp').read_text()
# Bounded best-bound branch and bound with conservative accounting of evictions.
# Quotient the search tree by future-relevant state; retain group order.
code=r"""
        std::map<std::vector<uint32_t>,float> futures;
        size_t erased=0,peakFutures=0;
        constexpr size_t futureCapacity=10000;
        const auto signature=[&](const N& p){
          std::vector<uint32_t> key{p.level};
          // Sites that no remaining option can consume are irrelevant.
          std::set<uint32_t> relevant;
          for(size_t j=p.level;j<JOBS.size();++j)
            for(const auto& o:JOBS[j].options){ RELEVANT }
          key.push_back(uint32_t(relevant.size()));
          for(auto v:relevant)key.push_back(v);
          key.push_back(uint32_t(p.groups.size()));
          for(size_t g=0;g<p.groups.size();++g){
            for(const auto& axis:p.groups[g]){
              key.push_back(uint32_t(axis.size()));
              for(auto [a,b]:axis)key.push_back(uint32_t(a)*256+uint32_t(b));
            }
            uint32_t bits;
            float d=p.maxDistancesOfPlacedAtomsPerGroup[g];
            std::memcpy(&bits,&d,sizeof(bits));key.push_back(bits);
          }
          return key;
        };
"""
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
    relevant=('for(const auto& site:o.sites)if(p.consumedFreeSites.contains(site))relevant.insert(uint32_t(site[0])*256+site[1]);' if typ=='GateNode' else 'if(!o.reuse&&p.consumedFreeSites.contains(o.site))relevant.insert(uint32_t(o.site[0])*256+o.site[1]);')
    i=s.index('        std::function<void(Ptr,float,size_t)> visit=',s.index('using N='+typ+';'))
    s=s[:i]+code.replace('JOBS',jobs).replace('RELEVANT',relevant)+s[i:]
    i=s.index('          ++expansions;',i)
    s=s[:i]+"""          if(useStrong){
            auto key=signature(*p);
            auto it=futures.find(key);
            if(it!=futures.end() && it->second<=p->lookaheadCost){++erased;return;}
            if(it!=futures.end())it->second=p->lookaheadCost;
            else if(futures.size()<futureCapacity)futures.emplace(std::move(key),p->lookaheadCost);
            peakFutures=std::max(peakFutures,futures.size());
          }
"""+s[i:]
s=s.replace('#include <cmath>','#include <cmath>\n#include <cstring>')
s=s.replace('<<peakPending<<","<<us<<','<<peakPending<<","<<us<<","<<erased<<","<<peakFutures<<')
s=s.replace('peak_pending,microseconds\\n','peak_pending,microseconds,erased,peak_futures\\n')
assert s.count('<<peakFutures')==2
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1]);libs=link_args[link_args.index('-o')+2:]
print('Compiling Almighty future quotient',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/almighty-cert.csv')],cwd=build,check=True)
print('Almighty run complete',flush=True)
