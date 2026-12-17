#include "study.hpp"
#include <fstream>
#include <iostream>
using namespace cert9;
using json=nlohmann::json;
int main(int argc,char**argv){
  std::ifstream in(argv[1]);json z;in>>z;Table t;
  for(auto&row:z.at("table")){
    auto&d=t.emplace_back();for(auto&o:row){
      Option x{};x.h=o.at(0);x.n=int(o.size())-1;
      for(int k=0;k<x.n;k++){auto&m=o.at(k+1);x.m[k]={m[0],m[1],m[2],m[3],m[4]};}d.push_back(x);
    }
  }
  for(int ms:{2,10,100,5000})for(int m:{9,14}){
    auto start=Clock::now();auto r=solve(t,z.at("cost"),ms,false,m==14&&z.at("stage")=="gate"?2:0,m==14);
    double sec=std::chrono::duration<double>(Clock::now()-start).count();
    std::cout<<json({{"method",m},{"budget_ms",ms},{"status",r.status},{"reason",r.why},{"solver_s",sec},{"witness",r.witness}}).dump()<<'\n';
  }
}
