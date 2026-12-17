from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/checkpoint'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/regeneration/cert_pilot.cpp').read_text()
# Fixed-size LRU cache of reusable prefix checkpoints.
s=s.replace("size_t serial=0,replays=0,replayGenerated=0,peakArchive=0;", """size_t serial=0,replays=0,replayGenerated=0,peakArchive=0;
        size_t hits=0,saved=0,peakCache=0;
        constexpr size_t cacheCapacity=32;
        using Path=std::vector<uint16_t>;
        std::map<Path,std::pair<Ptr,size_t>> cache;
        size_t clock=0;
        auto checkpoint=[&](const Path& path,const Ptr& p){
          if(path.empty())return;
          cache[path]={p,++clock};
          if(cache.size()>cacheCapacity){
            auto worst=std::min_element(cache.begin(),cache.end(),[](const auto& a,const auto& b){return a.second.second<b.second.second;});
            cache.erase(worst);
          }
          peakCache=std::max(peakCache,cache.size());
        };""")
old="""            if(r.path.size()>budget-expansions){unresolved=std::min(unresolved,r.b);break;}
            Ptr p=root;
            for(uint16_t opt:r.path){"""
new="""            Ptr p=root;
            size_t start=r.path.size();
            Path prefix=r.path;
            for(;start>0;--start){
              auto hit=cache.find(prefix);
              if(hit!=cache.end()){p=hit->second.first;hit->second.second=++clock;++hits;saved+=start;break;}
              prefix.pop_back();
            }
            if(r.path.size()-start>budget-expansions){unresolved=std::min(unresolved,r.b);break;}
            for(size_t k=start;k<r.path.size();++k){
              uint16_t opt=r.path[k];"""
assert s.count(old)==2
s=s.replace(old,new)
old="              p=*it;"
assert s.count(old)==2
s=s.replace(old,"              p=*it;prefix.push_back(opt);checkpoint(prefix,p);")
# Cache expanded live paths as well, so future archived descendants can reuse them.
old="          ++expansions;\n          for(auto& c:getNeighbors("
assert s.count(old)==2
s=s.replace(old,"""          Path expandedPath;
          for(auto p=e.p;p->parent;p=p->parent)expandedPath.push_back(p->option);
          std::reverse(expandedPath.begin(),expandedPath.end());
          checkpoint(expandedPath,e.p);
          ++expansions;
          for(auto& c:getNeighbors(""")
s=s.replace('<<replayGenerated<<','<<replayGenerated<<","<<hits<<","<<saved<<","<<peakCache<<')
s=s.replace('replay_generated\\n','replay_generated,cache_hits,saved_replays,peak_cache\\n')
assert s.count('<<peakCache')==2
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1]);libs=link_args[link_args.index('-o')+2:]
print('Compiling checkpoint comparator',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/checkpoint-cert.csv')],cwd=build,check=True)
print('Checkpoint run complete',flush=True)
