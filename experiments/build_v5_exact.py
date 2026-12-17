from pathlib import Path
import subprocess,shlex
root=Path(__file__).resolve().parents[1]
work=root/'build/v5-exact'
build=root/'build/baseline'
s=(root/'build/deadline-guard/audit.cpp').read_text()
for jobs in ['gateJobs','atomJobs']:
 marker='    struct BudgetExpired{};'
 i=s.index(marker,s.index('const auto directChild=',s.index('const auto directChild=')+1) if jobs=='atomJobs' else 0)
 s=s[:i]+'''
    size_t visits=0,pruned=0;
    bool complete=true;
    float optimum=original;
    for(const auto& job:JOBS)for(const auto& o:job.options)
      if(!(o.lookaheadCost>=0))throw std::runtime_error("negative cost");
    auto visit=[&](auto&& self,Ptr p)->void{
      if(++visits>500000){complete=false;return;}
      float v=cost(*p);
      if(isGoal(nJobs,*p)){optimum=std::min(v,optimum);return;}
      if(v>=optimum){++pruned;return;}
      for(auto c:getNeighbors(JOBS,p)){
        if(!(cost(*c)>=v))throw std::runtime_error("nonmonotone cost");
        self(self,c);if(!complete)return;
      }
    };
    visit(visit,root);
'''.replace('JOBS',jobs)+s[i:]
s=s.replace('<<evicted<<','<<evicted<<","<<visits<<","<<pruned<<","<<complete<<","<<(complete?optimum:-1.F)<<').replace('epochs,replayed,evicted','epochs,replayed,evicted,visits,pruned,complete,optimum')
s=s.replace('std::vector<size_t>{4,6}', 'std::vector<size_t>{4,6,2,8,10}')
assert s.count('visit(visit,root)')==2
cpp=work/'paper.cpp';cpp.write_text(s);obj=work/'paper.o';exe=work/'paper'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling exact',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
