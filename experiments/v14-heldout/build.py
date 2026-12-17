from pathlib import Path
import subprocess,shlex,sys
here=Path(__file__).resolve().parent;root=here.parents[1]
work=root/'build/v14-heldout';build=root/'build/baseline'
work.mkdir(exist_ok=True)
kind=sys.argv[1];assert kind in ('paper','audit')
s=(here.parent/"v9"/(kind+".in")).read_text()
s='#include "'+str(here/'certifier.hpp')+'"\n'+s
s=s.replace('static int bs_case=0;','static int bs_case=0,seq9=0;static std::ofstream evidence;')
for stage in ('gate','storage'):
 a=s.index('  // Baseline IDS incumbent;')
 b=s.index('    const auto directChild=',a)
 c=s.index('    struct BudgetExpired',b)
 d=s.rindex('  //===',c,s.index('  // Extract the final mapping',c))
 jobs='gateJobs' if stage=='gate' else 'atomJobs'
 code=s[a:b].replace('if(mode>=0)','if(mode>=0)').replace('  // Baseline IDS incumbent; independent certificate and targeted DFS repair.', '  // Read-only IDS certificate pass.').replace('    Ptr best=node;','')
 code=code.replace('    using N=', '    auto started9=cert9::Clock::now();\n    using N=')
 code+=s[b:c]
 code+='''
    cert9::Table table;
    for(const auto& j:JOBS){
      auto& row=table.emplace_back();row.reserve(j.options.size());
      for(const auto& o:j.options){
        cert9::Option item{};item.h=o.lookaheadCost;
        MOVES
        row.push_back(item);
      }
    }
    if(table.size()!=nJobs)throw std::runtime_error("job count");
    auto result=cert9::solve(table,original,limitMs,mode==1,(mode==4||mode==5) && std::string("STAGE")=="gate"?2:0,mode==5);
    if(result.alternative>=0){
      Ptr p=root;
      for(int k:result.witness)p=directChild(p,uint16_t(k));
      if(!isGoal(nJobs,*p)||cost(*p)!=result.alternative||cert9::enough(original,cost(*p)))
        throw std::runtime_error("native refutation mismatch");
    }
    auto us=std::chrono::duration_cast<std::chrono::microseconds>(cert9::Clock::now()-started9).count();
    bs_csv<<++seq9<<","<<bs_case<<",STAGE,"<<nJobs<<","<<original<<","<<result.base<<","<<result.pair<<","<<result.status<<","<<result.why<<","<<result.nodes<<","<<result.removed<<","<<result.alternative<<","<<us<<"\\n";
    if(evidence.is_open() && (std::string(result.status)!="open" || std::getenv("BS9_ALL"))){
      nlohmann::json data=nlohmann::json::array();
      for(const auto& row:table){
        auto line=nlohmann::json::array();
        for(const auto&o:row){
          auto x=nlohmann::json::array({o.h});
          for(int z=0;z<o.n;++z){auto m=o.m[z];x.push_back({m.x,m.y,m.u,m.v,m.d});}
          line.push_back(x);
        }
        data.push_back(line);
      }
      std::vector<int> ids;
      for(Ptr p=node;p->parent;p=p->parent)ids.push_back(p->option);
      std::reverse(ids.begin(),ids.end());
      evidence<<nlohmann::json({{"seq",seq9},{"stage","STAGE"},{"table",data},{"ids",ids},{"cost",original},{"status",result.status},{"witness",result.witness}}).dump()<<"\\n";
    }
  }
'''.replace('JOBS',jobs).replace('STAGE',stage).replace('MOVES', 'item.n=2;for(int i=0;i<2;++i)item.m[i]={j.currentSites[i][0],j.currentSites[i][1],o.sites[i][0],o.sites[i][1],o.distance[i]};' if stage=='gate' else 'item.n=o.reuse?0:1;if(item.n)item.m[0]={j.currentSite[0],j.currentSite[1],o.site[0],o.site[1],o.distance};')
 s=s[:a]+code+s[d:]
a=s.index('bs_csv<<std::setprecision');b=s.index('\n',a)
s=s[:a]+r'''bs_csv<<std::setprecision(10)<<"seq,case,stage,jobs,ids_cost,root,pair,status,reason,nodes,removed,alternative,us\n";
  if(const auto* f=std::getenv("BS9_EXPORT")){evidence.open(f);if(!evidence)return 6;}'''+s[b:]
if kind=='paper':s=s.replace('if(argc!=7)return 2;', 'if(argc!=7||std::string(argv[6])!="diagnostic")return 2;')
assert 'node=best' not in s and s.count('cert9::solve')==2
cpp=work/(kind+'.cpp');cpp.write_text(s);obj=work/(kind+'.o');exe=work/kind
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling certificate pass',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
