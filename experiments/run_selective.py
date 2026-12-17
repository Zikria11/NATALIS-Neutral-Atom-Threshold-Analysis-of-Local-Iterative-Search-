from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/selective'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/regeneration/cert_pilot.cpp').read_text()
# Extract the exact single-option transition from upstream neighbor generation.
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
    start=s.index('auto HeuristicPlacer::getNeighbors(const std::vector<'+typ.replace('Node','Job')+'>&')
    end=s.index('  return neighbors;',start)
    body=s[start:end]
    a=body.index('  const size_t ')
    b=body.index('  for (uint16_t i')
    pre=body[a:b]
    pre=pre.replace('  std::vector<std::shared_ptr<const '+typ+'>> neighbors;','')
    c=body.index('    const auto& option',b)
    d=body.index('    neighbors.emplace_back',c)
    step=body[c:d].replace('continue;','throw std::runtime_error("invalid replay option");')
    job='gateJob' if typ=='GateNode' else 'atomJob'
    fn='    const auto directChild=[&](const Ptr& node,uint16_t i)->Ptr{\n'+pre+'\n      if(i>='+job+'.options.size())throw std::runtime_error("invalid replay index");\n'+step+'\n      return std::make_shared<const '+typ+'>(std::move(child));\n    };\n'
    at=s.index('    const auto strong=',s.index('using N='+typ+';'))
    s=s[:at]+fn+s[at:]
    old='              auto children=getNeighbors(JOBS,p);\n              ++expansions;++replays;replayGenerated+=children.size();\n              auto it=std::find_if(children.begin(),children.end(),[&](const Ptr& c){return c->option==opt;});\n              if(it==children.end())throw std::runtime_error("invalid replay path");\n              p=*it;'.replace('JOBS',jobs)
    assert s.count(old)==1
    s=s.replace(old,"              p=directChild(p,opt);\n              ++expansions;++replays;++replayGenerated;")
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1]);libs=link_args[link_args.index('-o')+2:]
print('Compiling selective regeneration comparator',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/selective-cert.csv')],cwd=build,check=True)
print('Selective run complete',flush=True)
