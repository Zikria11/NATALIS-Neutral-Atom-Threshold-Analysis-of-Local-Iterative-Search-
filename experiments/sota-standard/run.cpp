#include "study.hpp"
#include <fstream>
#include <iostream>
#include <random>
#include <set>
using namespace cert9;
using json=nlohmann::json;
int main(int argc,char**argv){
  if(argc<5)return 2; // budget, reps, output path prefix, source files
  int ms=std::stoi(argv[1]),reps=std::stoi(argv[2]);
  std::string prefix=argv[3];
  std::ofstream out(prefix+".csv"),proof(prefix+".claims.jsonl");
  std::mt19937 rng(1612202731+ms);
  const std::vector<std::string> names={"plain","v9","v12","v14","astar","wastar","greedy","xup_like","xdp_like","focal_depth","potential","ida","wida","rbfs","bss","bulb","cabs","sma100","sma1000","smaplus100","smaplus1000","ees_like","bees_like","dps_like","optimistic_like"};
  out<<"file,seq,stage,jobs,options,rep,method,status,reason,nodes,removed,generated,peak,ns\n";
  for(int f=4;f<argc;++f){
    std::ifstream in(argv[f]);if(!in)return 3;std::string line;
    while(std::getline(in,line)){
      auto z=json::parse(line);Table t;size_t opts=0;
      for(auto&row:z.at("table")){
        auto& d=t.emplace_back();opts+=row.size();
        for(auto&o:row){
          Option x{};x.h=o.at(0);x.n=int(o.size())-1;if(x.n<0||x.n>2)return 4;
          for(int k=0;k<x.n;k++){auto&m=o.at(k+1);x.m[k]={m[0],m[1],m[2],m[3],m[4]};}
          d.push_back(x);
        }
      }
      std::set<std::string> seen;
      for(int rep=1;rep<=reps;rep++){
        std::vector<int> modes(names.size());std::iota(modes.begin(),modes.end(),0);std::shuffle(modes.begin(),modes.end(),rng);
        for(int m:modes){
          float u=z.at("cost");auto start=Clock::now();
          auto r=solve(t,u,ms,m==0,(m==2||m==3)&&z.at("stage")=="gate"?2:0,m==3,m>=4?m-4:-1);
          auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
          out<<argv[f]<<','<<z.at("seq")<<','<<z.at("stage").get<std::string>()<<','<<t.size()<<','<<opts<<','<<rep<<','<<names[m]<<','<<r.status<<','<<r.why<<','<<r.nodes<<','<<r.removed<<','<<r.generated<<','<<r.peak<<','<<ns<<'\n';
          if(std::string(r.status)!="open"){
            json claim={{"file",argv[f]},{"seq",z.at("seq")},{"status",r.status},{"witness",r.witness}};
            if(seen.insert(claim.dump()).second)proof<<claim.dump()<<'\n';
          }
        }
      }
    }
    out.flush();proof.flush();std::cerr<<argv[f]<<" done\n";
  }
}
