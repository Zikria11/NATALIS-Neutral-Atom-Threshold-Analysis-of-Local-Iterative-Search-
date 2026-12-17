from pathlib import Path
import subprocess
d=Path(__file__).resolve().parent;b=d.parents[1]/'build/v14'
s=(d.parents[1]/'build/v12/study.hpp').read_text()
def patch(a,v):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,v)
patch('bool plain,int variant=0){','bool plain,int variant=0,bool relaxed=false){')
patch('    std::vector<int> path(n);',r'''    // Relax one non-next future job; retain only its movements and the prefix groups.
    auto future_cut=[&](int j,const State&p){
      if(!relaxed||j!=1||n<3||p.ng==0)return false;
      int k=j+1;
      for(int a=j+2;a<n;++a)if(dom[a].size()<dom[k].size())k=a;
      unsigned counter=0;
      for(int q:dom[k]){
        if((counter++&15)==0)poll();
        const Option&o=t[k][q];bool conflict=false;
        for(int i=0;i<o.n;++i)for(int a=0;a<p.count;++a){
          const auto&m=o.m[i];const auto&other=*p.used[a];
          if(m.u==other.u&&m.v==other.v)conflict=true;
        }
        if(conflict)continue;
        float look=p.look;
        for(int i=j;i<n;++i)look+=i==k?o.h:h[i];
        auto allowed=[&](int move,int group){
          if(group>=p.ng)return true;
          for(int a=0;a<p.count;++a)if(p.group[a]==group&&!compatible(o.m[move],*p.used[a]))return false;
          return true;
        };
        auto below=[&](int g0,int g1){
          // At depth 1 the prefix contains at most 2 movements.
          std::array<float,4> maxima{};
          for(int a=0;a<p.ng;++a)maxima[a]=p.maximum[a];
          if(o.n>0)maxima[g0]=std::max(maxima[g0],o.m[0].d);
          if(o.n>1)maxima[g1]=std::max(maxima[g1],o.m[1].d);
          float v=look;
          for(int a=0;a<p.ng+2;++a)v+=std::sqrt(maxima[a]);
          return !enough(u,v);
        };
        if(o.n==0){if(below(0,0))return false;continue;}
        for(int a=0;a<p.ng+2;++a)if(allowed(0,a)){
          if(o.n==1){if(below(a,0))return false;continue;}
          for(int b=0;b<p.ng+2;++b){
            if(!allowed(1,b)||(a==b&&!compatible(o.m[0],o.m[1])))continue;
            if(below(a,b))return false;
          }
        }
      }
      return true;
    };
    std::vector<int> path(n);''')
patch('      if(j==n){r.witness=path;r.alternative=v;return false;}','      if(j==n){r.witness=path;r.alternative=v;return false;}\n      if(future_cut(j,p))return true;')
(b/'study.hpp').write_text(s)
subprocess.run(['g++','-std=c++20','-O3','-fno-fast-math','-ffp-contract=off','-I',str(b),str(d/'run.cpp'),'-o',str(b/'run')],check=True)
