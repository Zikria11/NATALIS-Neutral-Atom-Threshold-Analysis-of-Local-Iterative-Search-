from pathlib import Path
import subprocess
d=Path(__file__).resolve().parent;b=d.parents[1]/'build/v12'
s=(d.parent/'v9/certifier.hpp').read_text().replace('#include <vector>','#include <vector>\n#include <tuple>')
def patch(a,v):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,v)
patch('int ms,bool plain){','int ms,bool plain,int variant=0){')
patch('    std::vector<int> path(n);',r'''    if(variant>0){
      for(int j=0;j<n;++j){
        poll();if(dom[j].size()<2)continue;
        std::vector<std::tuple<float,float,int>> rank;
        rank.reserve(dom[j].size());unsigned counter=0;
        for(int k:dom[j]){
          if((counter++&31)==0)poll();
          auto&o=t[j][k];auto [x,y]=distances(o);float v=0;
          for(int i=0;i<n;++i)v+=i==j?o.h:h[i];
          rank.emplace_back(lb(v,std::max(x,d1),std::max(y,d2)),lb(o.h,x,y),k);
        }
        std::sort(rank.begin(),rank.end());poll();
        for(size_t i=0;i<rank.size();++i)dom[j][i]=std::get<2>(rank[i]);
      }
    }
    auto prefix_bound=[&](int j,const State&p){
      float v=p.look;
      for(int i=j;i<n;++i)v+=h[i];
      for(int g=0;g<p.ng;++g)v+=std::sqrt(p.maximum[g]);
      return v;
    };
    std::vector<int> path(n);''')
patch('      float v=p.look;\n      for(int i=j;i<n;++i)v+=h[i];\n      for(int g=0;g<p.ng;++g)v+=std::sqrt(p.maximum[g]);\n      if(enough(u,v))return true;', '      float v=prefix_bound(j,p);\n      if(enough(u,v))return true;')
patch('      for(int k:dom[j]){\n        State q=p;if(!q.add(t[j][k]))continue;\n        path[j]=k;if(!self(self,j+1,q))return false;\n      }',r'''      if(variant==2 && j<2 && dom[j].size()>1){
        std::vector<std::pair<float,int>> rank;rank.reserve(dom[j].size());unsigned counter=0;
        for(int k:dom[j]){
          if((counter++&31)==0)poll();
          State q=p;if(!q.add(t[j][k]))continue;
          float w=prefix_bound(j+1,q);
          if(!enough(u,w))rank.emplace_back(w,k);
        }
        std::sort(rank.begin(),rank.end());poll();
        for(auto [w,k]:rank){
          State q=p;if(!q.add(t[j][k]))throw std::runtime_error("child replay mismatch");
          path[j]=k;if(!self(self,j+1,q))return false;
        }
      }else for(int k:dom[j]){
        State q=p;if(!q.add(t[j][k]))continue;
        path[j]=k;if(!self(self,j+1,q))return false;
      }''')
(b/'study.hpp').write_text(s)
subprocess.run(['g++','-std=c++20','-O3','-fno-fast-math','-ffp-contract=off','-I',str(b),str(d/'run.cpp'),'-o',str(b/'run')],check=True)
