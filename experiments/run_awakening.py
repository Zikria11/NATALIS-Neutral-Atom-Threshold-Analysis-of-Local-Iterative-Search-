from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/awakening'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/validation-restored/cert_pilot.cpp').read_text()
# Bounded best-bound branch and bound with conservative accounting of evictions.
# Quotient the search tree by future-relevant state; retain group order.
code=r"""
        struct Future {std::vector<float> maxima;float look;};
        std::map<std::vector<uint32_t>,std::vector<Future>> futures;
        size_t erased=0,peakFutures=0,stored=0;
        constexpr size_t futureCapacity=10000;
        // Precompute distinct potential movements at each remaining depth.
        using Move=std::array<uint8_t,4>;
        std::vector<std::set<Move>> moves(JOBS.size()+1);
        for(size_t j=JOBS.size();j-->0;){
          moves[j]=moves[j+1];
          for(const auto& o:JOBS[j].options){ MOVES }
        }
        const auto signature=[&](const N& p){
          std::vector<uint32_t> key{p.level};
          std::set<uint32_t> relevant;
          for(size_t j=p.level;j<JOBS.size();++j)
            for(const auto& o:JOBS[j].options){ RELEVANT }
          key.push_back(uint32_t(relevant.size()));
          for(auto v:relevant)key.push_back(v);
          key.push_back(uint32_t(p.groups.size()));
          // Only compatibility with future moves matters, not the historical maps.
          for(const auto& group:p.groups){
            uint32_t word=0;unsigned bit=0;
            for(const auto& m:moves[p.level]){
              if(checkCompatibilityWithGroup(m[0],m[1],group[0]) &&
                 checkCompatibilityWithGroup(m[2],m[3],group[1]))word|=uint32_t(1)<<bit;
              if(++bit==32){key.push_back(word);word=0;bit=0;}
            }
            if(bit)key.push_back(word);
          }
          return key;
        };
"""
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
    relevant=('for(const auto& site:o.sites)if(p.consumedFreeSites.contains(site))relevant.insert(uint32_t(site[0])*256+site[1]);' if typ=='GateNode' else 'if(!o.reuse&&p.consumedFreeSites.contains(o.site))relevant.insert(uint32_t(o.site[0])*256+o.site[1]);')
    moves=('for(size_t k=0;k<2;++k){auto a=JOBS[j].currentSites[k];auto b=o.sites[k];moves[j].insert({a[0],b[0],a[1],b[1]});}' if typ=='GateNode' else 'if(!o.reuse){auto a=JOBS[j].currentSite;auto b=o.site;moves[j].insert({a[0],b[0],a[1],b[1]});}').replace('JOBS',jobs)
    i=s.index('        std::function<void(Ptr,float,size_t)> visit=',s.index('using N='+typ+';'))
    s=s[:i]+code.replace('JOBS',jobs).replace('RELEVANT',relevant).replace('MOVES',moves)+s[i:]
    i=s.index('          ++expansions;',i)
    s=s[:i]+"""          if(useStrong){
            auto key=signature(*p);
            auto it=futures.find(key);
            const auto le=[](const auto& a,const auto& b){
              for(size_t k=0;k<a.size();++k)if(a[k]>b[k])return false;
              return true;
            };
            if(it!=futures.end()){
              for(const auto& f:it->second)
                if(f.look<=p->lookaheadCost&&le(f.maxima,p->maxDistancesOfPlacedAtomsPerGroup)){++erased;return;}
            }
            if(stored<futureCapacity){
              futures[std::move(key)].push_back({p->maxDistancesOfPlacedAtomsPerGroup,p->lookaheadCost});
              ++stored;peakFutures=std::max(peakFutures,stored);
            }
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
print('Compiling Almighty second awakening',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/awakening-cert.csv')],cwd=build,check=True)
print('Awakening run complete',flush=True)
