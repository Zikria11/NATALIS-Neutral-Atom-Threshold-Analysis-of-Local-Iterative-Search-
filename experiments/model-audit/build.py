"""Separate native/extracted-state differential build, not timed."""
from pathlib import Path
import shlex,subprocess
root=Path(__file__).resolve().parents[2]
work=root/'build/model-audit';work.mkdir(exist_ok=True)
base=root/'build/baseline'
s=(root/'build/v14-heldout/paper.cpp').read_text()
marker='if(table.size()!=nJobs)throw std::runtime_error("job count");'
audit=r'''
    {
      static unsigned audited[3]={};
      const int bucket=nJobs<=4?0:nJobs<=8?1:2;
      const bool small=nJobs>0 && nJobs<=16 && std::ranges::all_of(table,[](const auto& r){return r.size()<=512;});
      if(small && audited[bucket]<8){
        ++audited[bucket];
        auto req=[](bool v){if(!v)throw std::runtime_error("MODEL CORRESPONDENCE MISMATCH");};
        std::vector<int> nativeIds;
        for(Ptr q=node;q->parent;q=q->parent)nativeIds.push_back(q->option);
        std::reverse(nativeIds.begin(),nativeIds.end());
        req(nativeIds.size()==table.size());
        size_t prefixes=0,options=0,feasible=0,deadends=0;
        auto stateEq=[&](const Ptr& q,const cert9::State& st){
          req(q->lookaheadCost==st.look);
          req(q->consumedFreeSites.size()==size_t(st.count));
          req(q->groups.size()==size_t(st.ng));
          req(q->maxDistancesOfPlacedAtomsPerGroup.size()==size_t(st.ng));
          std::vector<std::map<uint8_t,uint8_t>> hs(st.ng),vs(st.ng);
          for(int i=0;i<st.count;++i){
            const auto&m=*st.used[i];
            req(q->consumedFreeSites.contains(DiscreteSite{uint8_t(m.u),uint8_t(m.v)}));
            hs[st.group[i]].emplace(uint8_t(m.x),uint8_t(m.u));
            vs[st.group[i]].emplace(uint8_t(m.y),uint8_t(m.v));
          }
          float v=st.look;
          for(int g=0;g<st.ng;++g){
            const auto& [h,vert]=q->groups[g];
            req(h==hs[g] && vert==vs[g]);
            req(q->maxDistancesOfPlacedAtomsPerGroup[g]==st.maximum[g]);
            v+=std::sqrt(st.maximum[g]);
          }
          req(v==cost(*q));
        };
        for(int kind=0;kind<3;++kind){
          auto np=root;cert9::State st{};
          stateEq(np,st);
          for(size_t j=0;j<table.size();++j){
            ++prefixes;
            req(np->level==j);
            auto ns=getNeighbors(JOBS,np);
            std::vector<Ptr> children(table[j].size());
            for(const auto& q:ns){
              req(q->level==j+1 && q->option<children.size() && !children[q->option]);
              children[q->option]=q;
            }
            int chosen=-1;
            for(size_t k=0;k<table[j].size();++k){
              ++options;auto q=st;
              const bool ok=q.add(table[j][k]);
              req(ok==bool(children[k]));
              if(!ok)continue;
              ++feasible;stateEq(children[k],q);
              if((kind==0 && int(k)==nativeIds[j]) || (kind==1 && chosen<0) || kind==2)chosen=int(k);
            }
            if(chosen<0){req(kind!=0 && ns.empty());++deadends;break;}
            req(st.add(table[j][chosen]));
            np=children[chosen];
          }
          if(kind==0)req(isGoal(nJobs,*np) && cost(*np)==original);
        }
        std::cerr<<"BSMODEL,"<<seq9+1<<",STAGE,"<<nJobs<<","<<prefixes<<","<<options<<","<<feasible<<","<<deadends<<"\n";
      } else std::cerr<<"BSMODEL_SKIP,"<<seq9+1<<",STAGE,"<<nJobs<<","<<(small?"quota":"size")<<"\n";
    }
'''
assert s.count(marker)==2
for stage,jobs in [('gate','gateJobs'),('storage','atomJobs')]:
 a=s.index(marker); s=s[:a]+s[a:].replace(marker,marker.replace('job count','checked job count')+audit.replace('JOBS',jobs).replace('STAGE',stage),1)
cpp=work/'paper.cpp';cpp.write_text(s)
obj=work/'paper.o';exe=work/'paper'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=base,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link[link.index('-o')+2:]
subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=base,check=True)
subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=base,check=True)
