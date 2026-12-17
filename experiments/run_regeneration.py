from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/regeneration'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/frontier/cert_pilot.cpp').read_text()
code=r"""
        struct Entry {float b; size_t serial; Ptr p;};
        auto cmp=[](const Entry& a,const Entry& b){return std::tie(a.b,a.serial)<std::tie(b.b,b.serial);};
        std::multiset<Entry,decltype(cmp)> frontier(cmp);
        struct Record {float b; size_t serial; std::vector<uint16_t> path;};
        auto rc=[](const Record& a,const Record& b){return std::tie(a.b,a.serial)<std::tie(b.b,b.serial);};
        std::multiset<Record,decltype(rc)> archive(rc);
        constexpr size_t capacity=100, archiveCapacity=1000;
        size_t serial=0,replays=0,replayGenerated=0,peakArchive=0;
        float B=lower(*root);
        frontier.insert({B,serial++,root});
        peakPending=1;
        auto remember=[&](const Entry& e){
          std::vector<uint16_t> path;
          for(auto p=e.p;p->parent;p=p->parent)path.push_back(p->option);
          std::reverse(path.begin(),path.end());
          archive.insert({e.b,e.serial,std::move(path)});
          if(archive.size()>archiveCapacity){
            auto worst=std::prev(archive.end());
            unresolved=std::min(unresolved,worst->b);
            archive.erase(worst);
          }
          peakArchive=std::max(peakArchive,archive.size());
        };
        auto insert=[&](Entry e){
          frontier.insert(std::move(e));
          if(frontier.size()>capacity){
            auto worst=std::prev(frontier.end());
            remember(*worst);frontier.erase(worst);
          }
          peakPending=std::max(peakPending,frontier.size());
        };
        while(!frontier.empty()||!archive.empty()){
          bool restore=!archive.empty()&&(frontier.empty()||
            std::tie(archive.begin()->b,archive.begin()->serial)<std::tie(frontier.begin()->b,frontier.begin()->serial));
          float next=restore?archive.begin()->b:frontier.begin()->b;
          if(enough(U,next)||expansions>=budget)break;
          Entry e{0,0,nullptr};
          if(restore){
            auto r=*archive.begin();archive.erase(archive.begin());
            // Count every replay parent expansion toward the same budget.
            if(r.path.size()>budget-expansions){unresolved=std::min(unresolved,r.b);break;}
            Ptr p=root;
            for(uint16_t opt:r.path){
              auto children=getNeighbors(JOBS,p);
              ++expansions;++replays;replayGenerated+=children.size();
              auto it=std::find_if(children.begin(),children.end(),[&](const Ptr& c){return c->option==opt;});
              if(it==children.end())throw std::runtime_error("invalid replay path");
              p=*it;
            }
            e={r.b,r.serial,p};
          }else{
            auto it=frontier.begin();e=*it;frontier.erase(it);
          }
          if(isGoal(nJobs,*e.p)){
            float v=cost(*e.p);if(v<U){U=v;++improvements;}
            continue;
          }
          if(expansions>=budget){unresolved=std::min(unresolved,e.b);break;}
          ++expansions;
          for(auto& c:getNeighbors(JOBS,e.p)){
            float b=lower(*c);++evaluated;
            if(enough(U,b)){unresolved=std::min(unresolved,b);continue;}
            if(isGoal(nJobs,*c)){
              float v=cost(*c);if(v<U){U=v;++improvements;}
              continue;
            }
            insert({b,serial++,std::move(c)});
          }
        }
        if(!frontier.empty())unresolved=std::min(unresolved,frontier.begin()->b);
        if(!archive.empty())unresolved=std::min(unresolved,archive.begin()->b);
        float L=std::min(U,unresolved);
"""
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
 i=s.index('        struct Entry',s.index('using N='+typ+';'))
 j=s.index('        auto us=',i)
 s=s[:i]+code.replace('JOBS',jobs)+s[j:]
s=s.replace('<<peakPending<<","<<us<<','<<peakPending<<","<<us<<","<<peakArchive<<","<<replays<<","<<replayGenerated<<')
s=s.replace('peak_pending,microseconds\\n','peak_pending,microseconds,peak_archive,replay_expansions,replay_generated\\n')
assert s.count('<<peakArchive')==2
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1]);libs=link_args[link_args.index('-o')+2:]
print('Compiling regeneration comparator',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/regeneration-cert.csv')],cwd=build,check=True)
print('Regeneration run complete',flush=True)
