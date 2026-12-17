from pathlib import Path
import re, shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/pilot'
source=root/'upstream/qmap/src/na/zoned/layout_synthesizer/placer/HeuristicPlacer.cpp'
test=root/'upstream/qmap/test/na/zoned/test_heuristic_placer.cpp'
s=source.read_text()
s=s.replace('#include <algorithm>','#include <algorithm>\n#include <fstream>\n#include <iostream>\n#include <iomanip>\n#include <limits>\n#include <random>')
s=s.replace('namespace na::zoned {','static std::ofstream bs_csv;\nstatic int bs_case=0;\nnamespace na::zoned {',1)
hook=r'''
  // BS-IDS pilot: original jobs and original expansion/cost; independent exhaustive DFS.
  {
    using N = NODETYPE;
    using Ptr = std::shared_ptr<const N>;
    constexpr size_t limit=30000;
    size_t visited=0, leaves=0, checked=0, violations=0;
    bool complete=true;
    const float none=std::numeric_limits<float>::max();
    const auto bound=[&](const N& p) -> double {
      double S=p.lookaheadCost, M=0, D=0, H=0;
      for(float d:p.maxDistancesOfPlacedAtomsPerGroup){S+=std::sqrt(double(d)); M=std::max(M,double(d));}
      for(size_t j=p.level;j<JOBS.size();++j){
        double md=std::numeric_limits<double>::max(), mh=md;
        for(const auto& o:JOBS[j].options){
          DISTANCE_CODE
          md=std::min(md,d); mh=std::min(mh,double(o.lookaheadCost));
        }
        if(md==std::numeric_limits<double>::max()) return -1;
        D=std::max(D,md); H+=mh;
      }
      return S+std::max(0.0,std::sqrt(D)-std::sqrt(M))+H;
    };
    std::function<float(Ptr)> exact=[&](Ptr p)->float{
      if(visited>=limit){complete=false; return none;}
      ++visited;
      float best=none;
      if(isGoal(nJobs,*p)){++leaves; best=getCost(*p);}
      else for(const auto& c:getNeighbors(JOBS,p)){
        best=std::min(best,exact(c)); if(!complete)break;
      }
      if(complete && best!=none){
        ++checked;
        const double b=bound(*p);
        if(b<0 || b>double(best)+1e-5*std::max(1.0,double(best))) ++violations;
      }
      return best;
    };
    const float optimum=exact(std::make_shared<const N>());
    for(size_t cap: {size_t(0),size_t(10),size_t(100)}){
      float cost=none;
      try{
        auto result=cap==config_.queueCapacity ? node : iterativeDivingSearch<N>(
          std::make_shared<const N>(),
          [&](Ptr p){return getNeighbors(JOBS,p);},
          [&](const N& p){return isGoal(nJobs,p);},
          [&](const N& p){return getCost(p);},
          [&](const N& p){return getHeuristic(JOBS,deepeningFactor,deepeningValue,scaleFactors,p);},
          config_.trials,cap);
        cost=getCost(*result);
      }catch(const std::exception&){}
      bs_csv<<bs_case<<",KIND,"<<nJobs<<","<<cap<<","<<visited<<","<<leaves<<","<<complete<<","<<checked<<","<<violations<<",";
      if(cost!=none)bs_csv<<cost;
      bs_csv<<",";
      if(complete && optimum!=none)bs_csv<<optimum;
      bs_csv<<"\n"<<std::flush;
    }
  }
'''
for typ,jobs,kind,dist in [
 ('GateNode','gateJobs','gate','if(p.consumedFreeSites.contains(o.sites[0]) || p.consumedFreeSites.contains(o.sites[1])) continue; const double d=std::max(o.distance[0],o.distance[1]);'),
 ('AtomNode','atomJobs','storage','if(!o.reuse && p.consumedFreeSites.contains(o.site)) continue; const double d=o.reuse ? 0.0 : double(o.distance);')]:
    start=s.index('std::shared_ptr<const '+typ+'> node;')
    pos=s.index('  // Extract the final mapping',start)
    at=s.rfind('  //===',start,pos)
    code=hook.replace('NODETYPE',typ).replace('JOBS',jobs).replace('KIND',kind).replace('DISTANCE_CODE',dist)
    s=s[:at]+code+s[at:]
arch=re.search(r'constexpr std::string_view architectureJson = (R"\(.*?\)");',test.read_text(),re.S).group(1)
s+=r'''
int main(int argc,char** argv){
  if(argc!=2)return 2;
  bs_csv.open(argv[1]); if(!bs_csv)return 3;
  bs_csv<<std::setprecision(10)<<"case,stage,jobs,queue_capacity,visited,leaves,exact_complete,bounds_checked,bound_violations,ids_cost,exact_cost\n";
  auto arch=na::zoned::Architecture::fromJSONString(ARCHJSON);
  auto cfg=na::zoned::HeuristicPlacer::Config::createForMethod(na::zoned::HeuristicPlacer::Config::Method::IDS);
  cfg.queueCapacity=100;
  std::mt19937 rng(15122026);
  for(size_t n: {size_t(2),size_t(4),size_t(6)}){
    for(int rep=0;rep<3;++rep){
      ++bs_case;
      std::vector<na::zoned::TwoQubitGateLayer> layers;
      for(int k=0;k<2;++k){
        std::vector<qc::Qubit> q(n); std::iota(q.begin(),q.end(),0);
        std::shuffle(q.begin(),q.end(),rng);
        na::zoned::TwoQubitGateLayer layer;
        for(size_t i=0;i<n;i+=2)layer.push_back({q[i],q[i+1]});
        layers.push_back(layer);
      }
      try{
        na::zoned::HeuristicPlacer placer(arch,cfg);
        auto placements=placer.place(n,layers,{std::unordered_set<qc::Qubit>{}});
        std::cerr<<"case "<<bs_case<<" completed: "<<placements.size()<<" placements\n";
      }catch(const std::exception& e){std::cerr<<"case "<<bs_case<<" error: "<<e.what()<<"\n";}
    }
  }
}
'''.replace('ARCHJSON',arch)
generated=pilot/'exact_pilot.cpp'
generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'exact_pilot.o'; exe=pilot/'exact_pilot'
compile=[args[0],*flags,'-c',str(generated),'-o',str(obj)]
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1])
libs=link_args[link_args.index('-o')+2:]
link=[link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs]
print('Compiling isolated pilot',flush=True)
subprocess.run(compile,cwd=build,check=True)
print('Linking isolated pilot',flush=True)
subprocess.run(link,cwd=build,check=True)
print('Running exact-search pilot',flush=True)
subprocess.run([str(exe),str(root/'results/exact-pilot.csv')],cwd=build,check=True)
print('Pilot finished',flush=True)
