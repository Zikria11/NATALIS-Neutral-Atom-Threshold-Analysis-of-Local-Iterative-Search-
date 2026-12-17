from pathlib import Path
import subprocess,shlex
root=Path(__file__).resolve().parents[1]
work=root/'build/v7-select';build=root/'build/baseline'
s=(root/'build/v6-window/paper.cpp').read_text()
target='while(forced.is_null()&&!live.empty()'
assert s.count(target)==2
for cap in (6,12):
 s=s.replace(target,f'const bool active=nJobs<={cap};\n        while(active && forced.is_null()&&!live.empty()',1)
s=s.replace('<<verified<<','<<verified<<","<<active<<').replace('evicted,hits,verified','evicted,hits,verified,active')
assert s.count('<<active<<')==2
cpp=work/'paper.cpp';cpp.write_text(s);obj=work/'paper.o';exe=work/'paper'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling cache',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
