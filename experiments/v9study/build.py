from pathlib import Path
import subprocess
d=Path(__file__).resolve().parent
b=d.parents[1]/'build/v9study';b.mkdir(exist_ok=True)
s=(d.parent/'v9/certifier.hpp').read_text()
def patch(a,v):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,v)
patch('int ms,bool plain){','''int ms,int variant){
  const bool pair=variant==1 || variant==3 || variant>=5;
  const bool filter=variant>=4;''')
patch('if(!plain&&enough(u,r.pair))','if(pair&&enough(u,r.pair))')
patch('if(n>16)return r;','''if(variant<2){r.why="rootonly";return r;}
    if(n>(variant==6?64:16))return r;''')
patch('if(!plain)for','if(filter)for')
patch('std::max(y,d2)','pair?std::max(y,d2):0.F')
patch('    std::vector<int> path(n);','    if(n>16)return r;\n    std::vector<int> path(n);')
(b/'study.hpp').write_text(s)
subprocess.run(['g++','-std=c++20','-O3','-fno-fast-math','-ffp-contract=off','-I',str(b),str(d/'run.cpp'),'-o',str(b/'run')],check=True)
