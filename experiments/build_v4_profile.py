from pathlib import Path
import subprocess,shlex
root=Path(__file__).resolve().parents[1]
work=root/'build/v4-profile'
build=root/'build/baseline'
s=(root/'build/deadline-guard/paper.cpp').read_text()
def patch(a,b,n=2):
 global s
 assert s.count(a)==n,a
 s=s.replace(a,b)
patch('const auto deadline=began+', '''using Clock=std::chrono::steady_clock;
        struct Timer{
          long long& total;
          Clock::time_point start=Clock::now();
          ~Timer(){total+=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();}
        };
        long long invNs=0,childNs=0,boundNs=0,sortNs=0,queueNs=0,firstNs=-1;
        size_t completed=0;
        const auto deadline=began+''')
patch('const N& p){return useStrong?', 'const N& p){Timer timer{boundNs};return useStrong?')
patch('bool empty=(mode==9 && nJobs>32)?false:invert(*t.p,U,mask);','bool empty;{Timer timer{invNs};empty=(mode==9 && nJobs>32)?false:invert(*t.p,U,mask);}')
patch('auto c=directChild(t.p,static_cast<uint16_t>(i));','auto c=[&](){Timer timer{childNs};return directChild(t.p,static_cast<uint16_t>(i));}();')
patch('std::stable_sort(children.begin()', '{Timer timer{sortNs};std::stable_sort(children.begin()')
patch('auto shared=std::make_shared<const Mask>', '}{Timer timer{queueNs};auto shared=std::make_shared<const Mask>')
patch('push(std::move(k->second),k->first,shared);}', '''push(std::move(k->second),k->first,shared);}}
          if(++completed==1)firstNs=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-began).count();''')
patch('<<evicted<<','<<evicted<<","<<invNs<<","<<childNs<<","<<boundNs<<","<<sortNs<<","<<queueNs<<","<<completed<<","<<firstNs<<')
patch('epochs,replayed,evicted','epochs,replayed,evicted,inv_ns,child_ns,bound_ns,sort_ns,queue_ns,completed,first_ns',1)
cpp=work/'paper.cpp';cpp.write_text(s);obj=work/'paper.o';exe=work/'paper'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling profile',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
