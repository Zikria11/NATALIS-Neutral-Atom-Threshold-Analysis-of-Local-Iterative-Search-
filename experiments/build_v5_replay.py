from pathlib import Path
import subprocess,shlex
root=Path(__file__).resolve().parents[1]
work=root/'build/v5-replay';build=root/'build/baseline'
s=(root/'build/v5-cache/paper.cpp').read_text()
s=s.replace('static int bs_case=0;', '''static int bs_case=0,stageIndex=-1;
static nlohmann::json targets;
static std::ofstream paths;''')
s=s.replace('bs_case=1;bs_csv.open', '''std::ifstream cfgReplay(argv[6]);cfgReplay>>targets;
  paths.open(std::string(argv[1])+".paths");
  bs_case=1;bs_csv.open''')
s=s.replace('if(mode>=0){','''++stageIndex;
  const auto label=std::to_string(stageIndex);
  if(mode>=0 && targets.contains(label)){
    const auto spec=targets.at(label);
    const auto target=spec.at("cost").get<float>();''')
s=s.replace('Ptr best=node;', '''Ptr best=node;
    if(original!=spec.at("ids").get<float>())throw std::runtime_error("prior stage diverged");''')
s=s.replace('while(!live.empty()&&!enough(U,global())','while(U!=target&&!live.empty()&&!enough(U,global())')
s=s.replace('if(applyBest)node=best;', '''if(U!=target)throw std::runtime_error("target not recovered: "+label+" best "+std::to_string(U));
        node=best;
        std::vector<unsigned> seq;
        for(auto q=best;q->parent;q=q->parent)seq.push_back(q->option);
        std::reverse(seq.begin(),seq.end());
        paths<<label<<" "<<nlohmann::json(seq).dump()<<std::endl;''')
assert s.count('++stageIndex')==2 and s.count('U!=target')==4
cpp=work/'paper.cpp';cpp.write_text(s);obj=work/'paper.o';exe=work/'paper'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling cache',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
