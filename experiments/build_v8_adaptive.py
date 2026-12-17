from pathlib import Path
import subprocess,shlex
root=Path(__file__).resolve().parents[1]
work=root/'build/v8-adaptive';build=root/'build/baseline'
s=(root/'build/v7-select/paper.cpp').read_text()
s=s.replace('const auto deadline=began+std::chrono::milliseconds(budget);','''const auto deadline=began+std::chrono::milliseconds(budget);
        const bool adaptive=budget==25;
        size_t allowance=adaptive?3:budget;
        long long firstGain=-1,lastGain=-1;''')
s=s.replace('auto now=std::chrono::steady_clock::now();\n          if(epSteps','''auto now=std::chrono::steady_clock::now();
          if(adaptive && now>=began+std::chrono::milliseconds(allowance)){
            const double lb=global();
            if(allowance==3 && lb>0 && U<=1.20*lb)allowance=10;
            else if(allowance==10 && lb>0 && U<=1.08*lb)allowance=25;
            else break;
            if(now>=began+std::chrono::milliseconds(allowance))continue;
          }
          if(epSteps''')
s=s.replace('U=v;best=t.p;++improvements;', '''U=v;best=t.p;++improvements;
            lastGain=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
            if(firstGain<0)firstGain=lastGain;''')
s=s.replace('<<active<<','<<active<<","<<allowance<<","<<firstGain<<","<<lastGain<<","<<(20.0*double(original)<=21.0*double(L))<<').replace('hits,verified,active','hits,verified,active,allowance_ms,first_gain_us,last_gain_us,ids_cert')
assert s.count('if(adaptive &&')==2 and s.count('if(firstGain<0)')==2 and s.count('<<allowance<<')==2
cpp=work/'paper.cpp';cpp.write_text(s);obj=work/'paper.o';exe=work/'paper'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling cache',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
