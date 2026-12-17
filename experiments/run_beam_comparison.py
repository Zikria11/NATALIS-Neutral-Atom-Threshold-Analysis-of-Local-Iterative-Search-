from pathlib import Path
root=Path(__file__).resolve().parents[1]
template=(root/'experiments/run_sma_comparison.py').read_text()
a=template.index('code=r"""');b=template.index('for typ,jobs,stage in',a)
code=r'''
code=r"""
    // Beam slices with deterministic total ordering and regeneration.
    for(int mode:{0,1,2})for(size_t millis:{size_t(10),size_t(50)}){
      const auto began=std::chrono::steady_clock::now();
      const auto deadline=began+std::chrono::milliseconds(millis);
      const float inf=std::numeric_limits<float>::infinity();
      float U=original,L=strong(*root);
      size_t exp=0,gen=0,peak=1,scans=0,rounds=0;
      bool timeout=false;
      auto enough=[](float u,float l){return std::isfinite(u)&&20.0*double(u)<=21.0*double(l);};
      using Key=std::tuple<float,size_t,size_t>;
      using Beam=std::vector<std::pair<Key,Ptr>>;
      auto less=[](const auto&a,const auto&b){return a.first<b.first;};
      auto minimum=[&](const Beam& beam){float b=inf;for(const auto& x:beam)b=std::min(b,std::get<0>(x.first));return b;};
      auto slice=[&](const Beam& beam,const Key& cursor,size_t width,size_t held)->Beam{
        ++scans;Beam kept;
        for(size_t j=0;j<beam.size();++j){
          const auto& p=beam[j].second;++exp;
          for(size_t opt=0;opt<JOBS[p->level].options.size();++opt){
            if(std::chrono::steady_clock::now()>=deadline){timeout=true;return {};}
            const auto& o=JOBS[p->level].options[opt];
            INVALID
            auto c=directChild(p,uint16_t(opt));++gen;
            float b=std::max(std::get<0>(beam[j].first),strong(*c));Key key{b,j,opt};
            if(key<=cursor)continue;
            if(kept.size()==width+1&&key>=kept.front().first)continue;
            kept.emplace_back(key,std::move(c));std::push_heap(kept.begin(),kept.end(),less);
            if(kept.size()>width+1){std::pop_heap(kept.begin(),kept.end(),less);kept.pop_back();}
            peak=std::max(peak,held+beam.size()+kept.size()+1);
          }
        }
        std::sort(kept.begin(),kept.end(),less);
        return kept;
      };
      const Key startKey{-inf,0,0};
      Beam rootBeam{{Key{L,0,0},root}};
      size_t width=16;
      if(mode!=2){
        std::function<float(const Beam&,size_t,size_t)> visit=[&](const Beam& beam,size_t discrepancies,size_t held)->float{
          const float mb=minimum(beam);
          if(beam.empty()||enough(U,mb))return mb;
          if(beam.front().second->level==nJobs){
            for(const auto& t:beam)U=std::min(U,cost(*t.second));
            return inf;
          }
          if(std::chrono::steady_clock::now()>=deadline){timeout=true;return mb;}
          float cut=inf;Key cursor=startKey;size_t index=0;
          while(true){
            auto k=slice(beam,cursor,width,held);
            if(timeout)return std::min(cut,mb);
            if(k.empty())return cut;
            float next=inf;if(k.size()>width){next=std::get<0>(k.back().first);k.pop_back();}
            cursor=k.back().first;
            // BULB: the first slice incurs zero discrepancies; others incur one.
            if(mode==1&&index>0&&discrepancies==0)return std::min(cut,minimum(k));
            float sub=visit(k,discrepancies-(mode==1&&index>0?1:0),held+beam.size());
            cut=std::min(cut,sub);
            if(!std::isfinite(next))return cut;
            if(timeout||enough(U,next))return std::min(cut,next);
            ++index;
          }
        };
        for(size_t d=0;d<=nJobs;++d){
          ++rounds;float cut=visit(rootBeam,d,0);L=std::max(L,std::min(U,cut));
          if(mode==0||timeout||enough(U,L))break;
        }
      }else{
        // Complete anytime beam search: repeatedly double beam width.
        for(width=16;width<=4096;width*=2){
          ++rounds;Beam beam=rootBeam;float cut=inf;
          while(!beam.empty()){
            float b=minimum(beam);
            if(enough(U,b)){cut=std::min(cut,b);break;}
            if(beam.front().second->level==nJobs){for(auto& x:beam)U=std::min(U,cost(*x.second));break;}
            auto k=slice(beam,startKey,width,0);
            if(timeout){cut=std::min(cut,b);break;}
            if(k.size()>width){cut=std::min(cut,std::get<0>(k.back().first));k.pop_back();}
            beam=std::move(k);
          }
          L=std::max(L,std::min(U,cut));
          if(timeout||enough(U,L))break;
        }
      }
      auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
      bs_csv<<bs_case<<",STAGE,"<<nJobs<<","<<(mode==0?"beam_stack":mode==1?"bulb":"cabs")<<",16,"<<millis<<","<<original<<","<<U<<","<<L<<","<<enough(U,L)<<","<<exp<<","<<gen<<","<<peak<<",0,0,0,"<<rounds<<","<<us<<"\n"<<std::flush;
    }
"""
'''
s=template[:a]+code+template[b:]
s=s.replace("p=root/'build/sma-comparison'","p=root/'build/beam-comparison'").replace('sma-{arch}.csv','beam-{arch}.csv').replace('SMA tree','beam search')
s=s.replace('if(best->state->consumedFreeSites.contains(o.sites[0])||best->state->consumedFreeSites.contains(o.sites[1]))continue;','if(p->consumedFreeSites.contains(o.sites[0])||p->consumedFreeSites.contains(o.sites[1]))continue;').replace('if(!o.reuse&&best->state->consumedFreeSites.contains(o.site))continue;','if(!o.reuse&&p->consumedFreeSites.contains(o.site))continue;')
s=s.replace("direct=(root/'build/selective/cert_pilot.cpp').read_text()","direct=(root/'build/selective/cert_pilot.cpp').read_text()\ns='#include <tuple>\\n'+s")
(root/'experiments/run_beam_generated.py').write_text(s)
import subprocess,sys
subprocess.run([sys.executable,str(root/'experiments/run_beam_generated.py')],check=True)
