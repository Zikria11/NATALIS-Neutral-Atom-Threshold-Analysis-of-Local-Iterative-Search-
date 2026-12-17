from pathlib import Path
import subprocess
d=Path(__file__).resolve().parent
b=d.parents[1]/'build/v11'
s=(d.parent/'v10/certifier.hpp').read_text().replace('#include <vector>','#include <vector>\n#include <numeric>')
def patch(a,v):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,v)
patch('bool extend=false){','bool extend=false,int variant=0){')
patch('    if(!plain)for(int pass=0;pass<4;++pass){',r'''    // Feasible placements induce a matching in this relaxation.
    // Dummies represent absent movements and are private to the position.
    auto hallway=[&](bool support){
      std::vector<int> start(n+1);
      std::vector<std::vector<int>> adj;
      auto key=[](const Option&o,int k,int slot){
        if(k>=o.n)return 65536+slot;
        const auto&m=o.m[k];
        if(m.u<0||m.u>=256||m.v<0||m.v>=256)throw std::runtime_error("destination out of bounds");
        return 256*m.u+m.v;
      };
      for(int j=0;j<n;++j){
        poll();start[j]=int(adj.size());
        int count=1;
        for(int k:dom[j])count=std::max(count,t[j][k].n);
        for(int p=0;p<count;++p){
          auto&row=adj.emplace_back();
          for(int k:dom[j])row.push_back(key(t[j][k],p,start[j]+p));
          std::sort(row.begin(),row.end());row.erase(std::unique(row.begin(),row.end()),row.end());
        }
      }
      start[n]=int(adj.size());const int m=start[n];
      if(m>40)throw std::runtime_error("slot cap");
      std::vector<int> owner(65536+m,-1),order(m);std::iota(order.begin(),order.end(),0);
      std::sort(order.begin(),order.end(),[&](int a,int b){return adj[a].size()<adj[b].size();});
      auto augment=[&](auto&&self,int i,uint64_t&seen)->bool{
        if(seen&(uint64_t(1)<<i))return false;
        seen|=uint64_t(1)<<i;
        for(int dest:adj[i])if(owner[dest]<0||self(self,owner[dest],seen)){owner[dest]=i;return true;}
        return false;
      };
      for(int i:order){
        poll();uint64_t seen=0;
        if(!augment(augment,i,seen)){prove("hall");return false;}
      }
      if(!support)return true;
      std::vector<uint64_t> reach(m);
      uint64_t free=0;
      for(int i=0;i<m;++i){
        reach[i]|=uint64_t(1)<<i;
        for(int dest:adj[i]){
          int j=owner[dest];
          if(j<0)free|=uint64_t(1)<<i;
          else reach[i]|=uint64_t(1)<<j;
        }
      }
      for(int k=0;k<m;++k)for(int i=0;i<m;++i)if(reach[i]&(uint64_t(1)<<k))reach[i]|=reach[k];
      for(int j=0;j<n;++j){
        poll();float mh=inf,a=inf,b=inf;
        std::erase_if(dom[j],[&](int k){
          const auto&o=t[j][k];
          for(int i=start[j];i<start[j+1];++i){
            int own=owner[key(o,i-start[j],i)];
            if(own>=0 && !(reach[own]&((uint64_t(1)<<i)|free))){++r.removed;return true;}
          }
          auto [x,y]=distances(o);mh=std::min(mh,o.h);a=std::min(a,x);b=std::min(b,y);
          return false;
        });
        if(dom[j].empty()){prove("hall");return false;}
        h[j]=mh;d1=std::max(d1,a);d2=std::max(d2,b);
      }
      return true;
    };
    if(!plain)for(int pass=0;pass<4;++pass){''')
patch('      if(r.removed==before)break;','      if(variant==2 && !hallway(true))return r;\n      if(r.removed==before)break;')
patch('    if(n>16)return r;','    if(variant==1 && r.removed>0 && !hallway(false))return r;\n    if(n>16)return r;')
(b/'study.hpp').write_text(s)
subprocess.run(['g++','-std=c++20','-O3','-fno-fast-math','-ffp-contract=off','-I',str(b),str(d/'run.cpp'),'-o',str(b/'run')],check=True)
