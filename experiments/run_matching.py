"""Bottleneck matching relaxation, paired ablation on frozen validation suite."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
s=(root/'experiments/run_validation.py').read_text()
# Execute validation wrapper with a modified copy of its certificate generator.
marker="s=(root/'experiments/run_cert_pilot.py').read_text()"
assert s.count(marker)==1
inject=r'''
matching=r"""
      // Match remaining atoms to distinct free sites. Gate-pair coupling is
      // relaxed, so every feasible completion induces a matching.
      // Root only in this first ablation: bound overhead remains bounded.
      if(p.level==0 && JOBS.size()>=2){
        using Edge=std::pair<size_t,float>;
        std::vector<std::vector<Edge>> edges;
        std::map<size_t,size_t> ids;
        std::vector<float> thresholds{D};
        auto sitekey=[](const auto& s){return size_t(s[0])*256+size_t(s[1]);};
        auto add=[&](auto& row,size_t key,float d){
          auto [it,inserted]=ids.try_emplace(key,ids.size());
          row.emplace_back(it->second,d);
          if(d>D)thresholds.push_back(d);
        };
        for(size_t j=p.level;j<JOBS.size();++j){
          MATCH_ROWS
        }
        auto feasible=[&](float t){
          std::vector<int> owner(ids.size(),-1);
          for(size_t i=0;i<edges.size();++i){
            std::vector<unsigned char> seen(ids.size(),0);
            std::function<bool(size_t)> augment=[&](size_t u){
              for(auto [v,w]:edges[u]){
                if(w>t || seen[v])continue;
                seen[v]=1;
                if(owner[v]<0 || augment(size_t(owner[v]))){owner[v]=int(u);return true;}
              }
              return false;
            };
            if(!augment(i))return false;
          }
          return true;
        };
        if(!feasible(D)){
          std::sort(thresholds.begin(),thresholds.end());
          thresholds.erase(std::unique(thresholds.begin(),thresholds.end()),thresholds.end());
          if(!feasible(thresholds.back()))return std::numeric_limits<float>::infinity();
          size_t lo=0,hi=thresholds.size()-1;
          while(lo<hi){size_t mid=lo+(hi-lo)/2;if(feasible(thresholds[mid]))hi=mid;else lo=mid+1;}
          D=std::max(D,thresholds[lo]);
        }
      }
"""
gate=r"""
          std::vector<Edge> a,b;
          for(const auto& o:JOBS[j].options){
            if(p.consumedFreeSites.contains(o.sites[0]) || p.consumedFreeSites.contains(o.sites[1]))continue;
            const float d=std::max(o.distance[0],o.distance[1]);
            add(a,sitekey(o.sites[0]),d);add(b,sitekey(o.sites[1]),d);
          }
          edges.push_back(std::move(a));edges.push_back(std::move(b));
"""
atom=r"""
          std::vector<Edge> a;
          for(const auto& o:JOBS[j].options){
            if(!o.reuse && p.consumedFreeSites.contains(o.site))continue;
            add(a,o.reuse?size_t(65536)+j:sitekey(o.site),o.reuse?0.F:o.distance);
          }
          edges.push_back(std::move(a));
"""
# Insert specialization after the template hook's normal job-name substitutions.
needle="    s=s[:at]+code+s[at:]"
# This line is in exact generator, accessed via base in cert generator.
marker2="exec(compile(base,"
insertion="\nmatching="+repr(matching)+"\ngate="+repr(gate)+"\natom="+repr(atom)+"\n"
insertion+="base=base.replace("+repr(needle)+", "+repr("    code=code.replace('      const auto sum=', ("+repr(matching)+").replace('JOBS',jobs).replace('MATCH_ROWS', ("+repr(gate)+").replace('JOBS',jobs) if typ=='GateNode' else ("+repr(atom)+").replace('JOBS',jobs))+'      const auto sum=',1)\n"+needle)+")\n"
insertion+="base=base.replace(\"pilot=root/'build/validation-cert'\",\"pilot=root/'build/matching'\").replace('validation-cert.csv','matching-cert.csv')\n"
assert marker2 in s
s=s.replace(marker2,insertion+marker2)
'''
s=s.replace(marker,marker+"\n"+'\n'.join('    '+line if line else line for line in inject.splitlines()))
# Route generated output before executing the validation wrapper.
s=s.replace("pilot=root/'build/validation-cert'","pilot=root/'build/matching'").replace('validation-cert.csv','matching-cert.csv')
import sys
sys.argv=[__file__,'cert']
exec(compile(s,str(root/'experiments/run_validation.py'),'exec'),{'__file__':__file__})
