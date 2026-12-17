from pathlib import Path
import subprocess,shlex
root=Path(__file__).resolve().parents[1]
work=root/'build/v6-window';build=root/'build/baseline'
s=(root/'build/v5-cache/paper.cpp').read_text()
s='#include <sstream>\n#include <cstdio>\n'+s
s=s.replace('static int bs_case=0;',r'''static int bs_case=0,idx=-1;
static bool changed=false;
static nlohmann::json forced,decisions=nlohmann::json::array();
static long long forecastUs=0;
static std::vector<double> movement(const std::string& trace){
  std::vector<double> scores(1,0.);
  std::map<unsigned,std::pair<double,double>> pos;
  std::istringstream stream(trace);std::string line;
  bool moving=false;double longest=0;
  while(std::getline(stream,line)){
    unsigned id;double x,y;
    if(std::sscanf(line.c_str(),"atom (%lf, %lf) atom%u",&x,&y,&id)==3){pos[id]={x,y};continue;}
    if(line.starts_with("@+ ")){
      if(moving)throw std::runtime_error("unclosed move");
      if(line.starts_with("@+ cz "))scores.push_back(0.);
      if(line.starts_with("@+ move [")){moving=true;longest=0;}
      else if(line.starts_with("@+ move")){
        if(std::sscanf(line.c_str(),"@+ move (%lf, %lf) atom%u",&x,&y,&id)!=3)throw std::runtime_error("unexpected move");
        auto& p=pos.at(id);scores.back()+=std::sqrt(std::hypot(p.first-x,p.second-y));p={x,y};
      }
    }else if(moving){
      if(line=="]"){scores.back()+=std::sqrt(longest);moving=false;continue;}
      if(std::sscanf(line.c_str()," (%lf, %lf) atom%u",&x,&y,&id)!=3)throw std::runtime_error("bad move");
      auto& p=pos.at(id);longest=std::max(longest,std::hypot(p.first-x,p.second-y));p={x,y};
    }
  }
  if(moving)throw std::runtime_error("incomplete move");
  return scores;
}''')
s=s.replace('if(mode>=0){','if(mode>=0 && (++idx>=0) && (forced.is_null() || forced.contains(std::to_string(idx)))){')
s=s.replace('float U=original, unresolved=std::numeric_limits<float>::infinity();','''float U=original, unresolved=std::numeric_limits<float>::infinity();
        if(!forced.is_null()){
          best=root;
          for(auto i:forced.at(std::to_string(idx)).get<std::vector<uint16_t>>())best=directChild(best,i);
          U=cost(*best);if(!isGoal(nJobs,*best)||!(U<original))throw std::runtime_error("invalid replay");
        }''')
s=s.replace('while(!live.empty()&&!enough(U,global())','while(forced.is_null()&&!live.empty()&&!enough(U,global())')
s=s.replace('if(applyBest)node=best;', 'changed=U<original;if(applyBest)node=best;')
a=s.index('  for (size_t layer = 0;',s.index('auto HeuristicPlacer::place(\n'))
b=s.index('  return placement;',a)
s=s[:a]+r'''
  const size_t n=twoQubitGateLayers.size();
  const std::unordered_set<qc::Qubit> empty;
  const TwoQubitGateLayer none;
  const auto step=[&](const Placement& prior,size_t j,bool storage){
    const auto& prev=j?reuseQubits.at(j-1):empty;
    const auto& reuse=j<reuseQubits.size()?reuseQubits[j]:empty;
    const auto& gates=twoQubitGateLayers.at(j);
    const auto& next=j+1<n?twoQubitGateLayers[j+1]:none;
    if(storage)return placeAtomsInStorageZone(prior,reuse,gates,next);
    return placeGatesInEntanglementZone(prior,prev,gates,reuse,next);
  };
  for(size_t t=0;t<2*n;++t){
    size_t layer=t/2;bool storage=t%2;
    changed=false;
    auto candidate=step(placement.back(),layer,storage);
    if(changed && applyBest){
      auto begin=std::chrono::steady_clock::now();
      int saved=mode;mode=-1;
      auto baseline=step(placement.back(),layer,storage);
      const auto forecast=[&](const Placement& choice){
        std::vector<Placement> p{placement[2*layer]};
        if(storage)p.push_back(placement.back());
        p.push_back(choice);
        const auto end=std::min(n,layer+2+size_t(storage));
        for(size_t j=t+1;j<2*end;++j)p.push_back(step(p.back(),j/2,j%2));
        IndependentSetRouter::Config rc;rc.method=IndependentSetRouter::Config::Method::STRICT;
        IndependentSetRouter router(architecture_.get(),rc);
        CodeGenerator gen(architecture_.get(),{});
        std::vector<SingleQubitGateLayer> blank((p.size()+1)/2);
        auto code=gen.generate(blank,p,router.route(p));
        std::ostringstream text;text<<code;
        auto scores=movement(text.str());
        if(scores.size()!=blank.size())throw std::runtime_error("CZ count");
        const size_t start=storage?1:0;
        return scores[start]+(start+1<scores.size()?scores[start+1]:0.);
      };
      double before=forecast(baseline),after=forecast(candidate);
      mode=saved;
      bool take=after+1e-8<before;
      decisions.push_back({{"row",idx},{"layer",layer},{"storage",storage},{"before",before},{"after",after},{"take",take}});
      if(!take && forced.is_null())candidate=std::move(baseline);
      forecastUs+=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-begin).count();
    }
    placement.push_back(std::move(candidate));
  }
''' + s[b:]
s=s.replace('bs_case=1;bs_csv.open','if(const auto* f=std::getenv("REPLAY_PATHS")){std::ifstream in(f);in>>forced;}\n  bs_case=1;bs_csv.open')
s=s.replace('row["wall_us"]=', 'row["decisions"]=decisions;row["forecast_us"]=forecastUs;row["wall_us"]=')
assert s.count('changed=U<original')==2
cpp=work/'paper.cpp';cpp.write_text(s);obj=work/'paper.o';exe=work/'paper'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling cache',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
