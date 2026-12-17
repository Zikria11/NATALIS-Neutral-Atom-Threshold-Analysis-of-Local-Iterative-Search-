from pathlib import Path
import subprocess
d=Path(__file__).resolve().parent;b=d.parents[1]/'build/v13'
s=(d.parents[1]/'build/v12/study.hpp').read_text()
def patch(a,v):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,v)
patch('bool plain,int variant=0){','bool plain,int variant=0,bool ranked=false){')
patch('''      for(int g=0;g<p.ng;++g)v+=std::sqrt(p.maximum[g]);
      return v;''', '''      const float look_floor=v;
      for(int g=0;g<p.ng;++g)v+=std::sqrt(p.maximum[g]);
      // A leaf must return the exact native score, even when ranked is enabled.
      if(!ranked||j==n)return v;
      float first=0,second=0;
      for(int g=0;g<p.ng;++g){
        float q=p.maximum[g];
        if(q>=first){second=first;first=q;}
        else if(q>second)second=q;
      }
      return std::max(v,lb(look_floor,std::max(d1,first),std::max(d2,second)));''')
(b/'study.hpp').write_text(s)
subprocess.run(['g++','-std=c++20','-O3','-fno-fast-math','-ffp-contract=off','-I',str(b),str(d/'run.cpp'),'-o',str(b/'run')],check=True)
