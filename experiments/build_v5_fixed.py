from pathlib import Path
import subprocess,shlex
root=Path(__file__).resolve().parents[1]
work=root/'build/v5-fixed';build=root/'build/baseline'
s=(root/'build/v5-replay/paper.cpp').read_text()
s=s.replace('throw std::runtime_error("prior stage diverged")','throw std::runtime_error("prior stage diverged "+label+" cost "+std::to_string(original))')
mark='float U=original, unresolved=std::numeric_limits<float>::infinity();'
for jobs in ['atomJobs','gateJobs']:
 idx=s.rindex(mark) if jobs=='atomJobs' else s.index(mark)
 idx+=len(mark)
 s=s[:idx]+'''
        if(spec.contains("path")){
          best=root;
          for(auto i:spec.at("path").get<std::vector<uint16_t>>())best=directChild(best,i);
          if(!isGoal(nJobs,*best)||cost(*best)!=target)throw std::runtime_error("incorrect path");
          U=target;
        }else if(spec.contains("rank")){
          stop=std::chrono::steady_clock::time_point::max();
          int rank=spec.at("rank").get<int>();
          size_t visits=0;
          auto dfs=[&](auto&& self,Ptr q)->bool{
            if(++visits>3000000)throw std::runtime_error("limit");
            if(isGoal(nJobs,*q)){
              if(cost(*q)==target && rank--==0){best=q;U=target;return true;}
              return false;
            }
            if(strong(*q)>target)return false;
            for(auto z:getNeighbors(JOBS,q))if(self(self,z))return true;
            return false;
          };
          if(!dfs(dfs,root))throw std::runtime_error("no such rank "+label);
        }
'''.replace('JOBS',jobs)+s[idx:]
cpp=work/'paper.cpp';cpp.write_text(s);obj=work/'paper.o';exe=work/'paper'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling cache',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
