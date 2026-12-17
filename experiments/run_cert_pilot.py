from pathlib import Path
root=Path(__file__).resolve().parents[1]
base=(root/'experiments/run_exact_pilot.py').read_text()
start=base.index("hook=r'''")
end=base.index("for typ,jobs,kind,dist in [",start)
hook=r"""hook=r'''
  // Baseline IDS incumbent; independent certificate and targeted DFS repair.
  {
    using N=NODETYPE;
    using Ptr=std::shared_ptr<const N>;
    auto root=std::make_shared<const N>();
    auto cost=[&](const N& p){return getCost(p);};
    const float original=cost(*node);
    const auto strong=[&](const N& p)->float{
      // Lower bound on the actual float objective, preserving operation order.
      float look=p.lookaheadCost, D=0.F;
      for(size_t j=p.level;j<JOBS.size();++j){
        float md=std::numeric_limits<float>::max(), mh=md;
        for(const auto& o:JOBS[j].options){
          DISTANCE_CODE
          if(!std::isfinite(d) || d<0 || !std::isfinite(o.lookaheadCost) || o.lookaheadCost<0)
            throw std::runtime_error("invalid option cost");
          md=std::min(md,float(d)); mh=std::min(mh,o.lookaheadCost);
        }
        if(md==std::numeric_limits<float>::max())return std::numeric_limits<float>::infinity();
        D=std::max(D,md);
        look+=mh;
      }
      const auto sum=[&](size_t bump)->float{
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
      return std::max(cost(p),b);
    };
    for(bool useStrong:{false,true}){
      for(size_t budget:{size_t(0),size_t(100),size_t(1000)}){
        const auto began=std::chrono::steady_clock::now();
        const auto lower=[&](const N& p){return useStrong?strong(p):cost(p);};
        float U=original, unresolved=std::numeric_limits<float>::infinity();
        size_t expansions=0, evaluated=0, improvements=0, peakPending=0;
        const auto enough=[](float u,float l){return std::isfinite(u) && 20.0*double(u)<=21.0*double(l);};
        std::function<void(Ptr,float,size_t)> visit=[&](Ptr p,float b,size_t pending){
          peakPending=std::max(peakPending,pending+1);
          if(enough(U,b)){unresolved=std::min(unresolved,b);return;}
          if(isGoal(nJobs,*p)){float v=cost(*p); if(v<U){U=v;++improvements;}return;}
          if(expansions>=budget){unresolved=std::min(unresolved,b);return;}
          ++expansions;
          std::vector<std::pair<float,Ptr>> children;
          for(auto& c:getNeighbors(JOBS,p)){float cb=lower(*c); ++evaluated; children.emplace_back(cb,std::move(c));}
          std::stable_sort(children.begin(),children.end(),[](const auto& a,const auto& b){return a.first<b.first;});
          peakPending=std::max(peakPending,pending+children.size());
          for(size_t k=0;k<children.size();++k)visit(std::move(children[k].second),children[k].first,pending+children.size()-k-1);
        };
        float B=lower(*root);
        visit(root,B,0);
        float L=std::min(U,unresolved);
        auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
        bs_csv<<bs_case<<",KIND,"<<nJobs<<","<<useStrong<<","<<budget<<","<<original<<","<<B<<","<<U<<","<<L<<","<<enough(U,L)<<","<<expansions<<","<<evaluated<<","<<improvements<<","<<peakPending<<","<<us<<"\n"<<std::flush;
      }
    }
  }
'''
"""
base=base[:start]+hook+base[end:]
base=base.replace("pilot=root/'build/pilot'","pilot=root/'build/certpilot'")
base=base.replace("#include <random>","#include <random>\\n#include <chrono>")
base=base.replace('case,stage,jobs,queue_capacity,visited,leaves,exact_complete,bounds_checked,bound_violations,ids_cost,exact_cost','case,stage,jobs,strong,budget,ids_cost,root_bound,upper,lower,certified,expansions,evaluated,improvements,peak_pending,microseconds')
base=base.replace("exact-pilot.csv","cert-pilot.csv").replace("exact_pilot.cpp","cert_pilot.cpp").replace("exact_pilot.o","cert_pilot.o").replace("pilot/'exact_pilot'","pilot/'cert_pilot'")
exec(compile(base,str(root/'experiments/run_exact_pilot.py'),'exec'),{'__file__':str(root/'experiments/run_cert_pilot.py')})
