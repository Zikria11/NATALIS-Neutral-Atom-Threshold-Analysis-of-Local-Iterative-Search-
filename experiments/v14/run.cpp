#include "study.hpp"
#include <iostream>
#include <fstream>
#include <random>
#include <set>
using namespace cert9;
using json=nlohmann::json;
int main(int argc,char**argv){
  std::mt19937 rng(1612202721);
  std::cout<<"file,seq,stage,jobs,rep,variant,status,reason,nodes,removed,ns\n";
  std::ofstream proof("claims.jsonl");
  for(int f=1;f<argc;++f){
    std::ifstream in(argv[f]);if(!in)return 2;
    std::string line;
    while(std::getline(in,line)){
      auto z=json::parse(line);Table t;
      for(auto&row:z.at("table")){
        auto& d=t.emplace_back();
        for(auto&o:row){
          Option x{};x.h=o.at(0);x.n=int(o.size())-1;
          if(x.n<0||x.n>2)return 3;
          for(int k=0;k<x.n;k++){auto&m=o.at(k+1);x.m[k]={m[0],m[1],m[2],m[3],m[4]};}
          d.push_back(x);
        }
      }
      std::set<std::string> seen;
      for(int rep=1;rep<=3;rep++){
        std::array<int,4> modes{0,1,2,3};
        std::shuffle(modes.begin(),modes.end(),rng);
        for(int m:modes){
          float u=z.at("cost");auto start=Clock::now();
          auto r=solve(t,u,2,false,m%2==1 && z.at("stage")=="gate"?2:0,m>=2);
          auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
          std::cout<<argv[f]<<','<<z.at("seq")<<','<<z.at("stage").get<std::string>()<<','<<t.size()<<','<<rep<<','<<m<<','<<r.status<<','<<r.why<<','<<r.nodes<<','<<r.removed<<','<<ns<<'\n';
          if(std::string(r.status)!="open"){
            json claim={{"file",argv[f]},{"seq",z.at("seq")},{"status",r.status},{"witness",r.witness}};
            if(seen.insert(claim.dump()).second)proof<<claim.dump()<<'\n';
          }
        }
      }
    }
    std::cerr<<argv[f]<<" done\n";
  }
}
