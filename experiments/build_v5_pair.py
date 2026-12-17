from pathlib import Path
import subprocess,shlex,sys
root=Path(__file__).resolve().parents[1]
work=root/'build/v5-pair'
build=root/'build/baseline'
kind=sys.argv[1]
assert kind in ('audit','paper')
s=(root/'build/deadline-guard'/(kind+'.cpp')).read_text()
marker='        push(root,B,std::make_shared<const Mask>(initial));'
assert s.count(marker)==2
s=s.replace(marker,'''
        try{
          poll(true);
          float look=0,first=0,second=0;
          auto sign=[](int a,int b){return (a>b)-(a<b);};
          for(const auto& j:gateJobs){
            float h=inf,d1=inf,d2=inf;
            for(const auto& o:j.options){
              poll();
              bool split=false;
              for(size_t k=0;k<2;++k)
                split |= sign(j.currentSites[0][k],j.currentSites[1][k])!=sign(o.sites[0][k],o.sites[1][k]);
              h=std::min(h,o.lookaheadCost);
              d1=std::min(d1,float(std::max(o.distance[0],o.distance[1])));
              d2=std::min(d2,split?float(std::min(o.distance[0],o.distance[1])):0.F);
            }
            look+=h;first=std::max(first,d1);second=std::max(second,d2);
          }
          float a=std::sqrt(first),b=std::sqrt(second);
          B=std::max(B,std::min((look+a)+b,(look+b)+a));
        }catch(const BudgetExpired&){}
'''+marker,1)
if kind=='audit':s=s.replace('std::vector<size_t>{4,6}', 'std::vector<size_t>{4,6,2,8,10}')
cpp=work/(kind+'.cpp');cpp.write_text(s);obj=work/(kind+'.o');exe=work/kind
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling pair',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
