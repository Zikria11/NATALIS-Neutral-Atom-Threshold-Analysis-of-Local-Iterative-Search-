#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <chrono>
#include <stdexcept>
#include <vector>
#include <tuple>
#include <cstdint>
#include <limits>
#include <nlohmann/json.hpp>
namespace cert9 {
using Clock=std::chrono::steady_clock;
struct Move { int x,y,u,v;float d; };
struct Option {float h; int n; Move m[2];};
using Table=std::vector<std::vector<Option>>;
inline int sign(int x){return (x>0)-(x<0);}
inline bool compatible(const Move&a,const Move&b){
  return sign(a.x-b.x)==sign(a.u-b.u) && sign(a.y-b.y)==sign(a.v-b.v);
}
inline bool enough(float u,float l){return 20.*double(u)<=21.*double(l);}
struct Cutoff{};
struct Result{
  const char* status="open";
  const char* why="size";
  float base=0,pair=0,alternative=-1;
  size_t nodes=0,removed=0;
  std::vector<int> witness;
};
struct State{
  const Move* used[32];
  int group[32];
  float maximum[32];
  int count=0,ng=0;
  float look=0;
  bool add(const Option&o){
    for(int i=0;i<o.n;++i){
      auto& a=o.m[i];unsigned blocked=0;
      for(int j=0;j<count;++j){
        auto& b=*used[j];
        if(a.u==b.u&&a.v==b.v)return false;
        if(!compatible(a,b))blocked|=1u<<group[j];
      }
      int g=0;while(g<ng&&(blocked&(1u<<g)))++g;
      if(g==ng)maximum[ng++]=a.d;
      else maximum[g]=std::max(maximum[g],a.d);
      used[count]=&a;group[count++]=g;
    }
    look+=o.h;return true;
  }
};
inline Result solve(const Table&t,float u,int ms,bool plain,int variant=0,bool relaxed=false){
  Result r;const int n=int(t.size());
  if(!std::isfinite(u)||u<0)throw std::runtime_error("bad IDS cost");
  const auto end=Clock::now()+std::chrono::milliseconds(ms);
  auto poll=[&](){if(Clock::now()>=end)throw Cutoff{};};
  const float inf=std::numeric_limits<float>::infinity();
  std::vector<float> h(n,inf);float d1=0,d2=0;
  auto distances=[](const Option&o){
    float a=o.n?o.m[0].d:0,b=o.n==2?o.m[1].d:0;
    return std::pair<float,float>{std::max(a,b),o.n==2&&!compatible(o.m[0],o.m[1])?std::min(a,b):0.F};
  };
  auto lb=[](float l,float a,float b){
    a=std::sqrt(a);b=std::sqrt(b);
    return std::min((l+a)+b,(l+b)+a);
  };
  auto prove=[&](const char* why){r.status="certified";r.why=why;};
  try{
    float look=0;
    for(int j=0;j<n;++j){
      poll();float a=inf,b=inf;
      for(const auto&o:t[j]){
        if(!(o.h>=0&&std::isfinite(o.h)))throw std::runtime_error("bad lookahead");
        for(int i=0;i<o.n;++i)if(!(o.m[i].d>=0&&std::isfinite(o.m[i].d)))throw std::runtime_error("bad distance");
        if(o.n==2 && o.m[0].u==o.m[1].u&&o.m[0].v==o.m[1].v)throw std::runtime_error("degenerate gate");
        auto [x,y]=distances(o);
        a=std::min(a,x);b=std::min(b,y);h[j]=std::min(h[j],o.h);
      }
      if(!std::isfinite(h[j]))throw std::runtime_error("empty domain");
      d1=std::max(d1,a);d2=std::max(d2,b);look+=h[j];
    }
    r.base=look+std::sqrt(d1);r.pair=lb(look,d1,d2);
    if(r.pair>u)throw std::runtime_error("root exceeds feasible cost");
    if(enough(u,r.base)){prove("root");return r;}
    if(!plain&&enough(u,r.pair)){prove("pair");return r;}
    if(n>16)return r;
    std::vector<std::vector<int>> dom(n);
    for(int j=0;j<n;++j)for(int k=0;k<int(t[j].size());++k)dom[j].push_back(k);
    if(!plain)for(int pass=0;pass<4;++pass){
      auto before=r.removed;
      for(int j=0;j<n;++j){
        poll();float mh=inf,a=inf,b=inf;
        std::erase_if(dom[j],[&](int k){
          const auto&o=t[j][k];auto [x,y]=distances(o);float v=0;
          for(int i=0;i<n;++i)v+=i==j?o.h:h[i];
          if(enough(u,lb(v,std::max(x,d1),std::max(y,d2)))){++r.removed;return true;}
          mh=std::min(mh,o.h);a=std::min(a,x);b=std::min(b,y);return false;
        });
        if(dom[j].empty()){prove("filter");return r;}
        h[j]=mh;d1=std::max(d1,a);d2=std::max(d2,b);
      }
      if(r.removed==before)break;
    }
    if(variant>0){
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
    // Relax one non-next future job; retain only its movements and the prefix groups.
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
    std::vector<int> path(n);
    auto dfs=[&](auto&& self,int j,const State&p)->bool{
      if((r.nodes++&31)==0)poll();
      float v=prefix_bound(j,p);
      if(enough(u,v))return true;
      if(j==n){r.witness=path;r.alternative=v;return false;}
      if(future_cut(j,p))return true;
      if(variant==2 && j<2 && dom[j].size()>1){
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
      }
      return true;
    };
    if(dfs(dfs,0,State{}))prove("tree");
    else {r.status="refuted";r.why="witness";}
  }catch(const Cutoff&){r.why="timeout";}
  return r;
}
}
