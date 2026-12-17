from pathlib import Path
import shlex,subprocess,os
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
p=root/'build/end-to-end';p.mkdir(exist_ok=True)
s=(root/'build/heldout-erasure/cert_pilot.cpp').read_text()
s='#include "na/zoned/Compiler.hpp"\n'+s
s=s.replace('static std::ofstream bs_csv;','static std::ofstream bs_csv;\nstatic bool bs_apply=false;')
s=s.replace('  // Baseline IDS incumbent; independent certificate and targeted DFS repair.\n  {','  // Optional certified repair that propagates the actual solution.\n  if(bs_apply){')
s=s.replace('for(size_t budget:{size_t(0),size_t(100),size_t(1000)})','for(size_t budget:{size_t(1000)})')
s=s.replace('float U=original, unresolved=','Ptr best=node;\n        float U=original, unresolved=')
s=s.replace('if(v<U){U=v;++improvements;}','if(v<U){U=v;best=p;++improvements;}')
s=s.replace('float L=std::min(U,unresolved);','float L=std::min(U,unresolved);\n        node=best;')
assert s.count('node=best;')==2 and s.count('best=p;')==2
s=s.replace('if(argc!=3)return 2;','if(argc!=4)return 2;\n  bs_apply=std::string(argv[3])=="erasure";\n  std::ofstream summary(std::string(argv[1])+".summary.jsonl");')
s=s.replace('auto cfg=na::zoned::HeuristicPlacer::Config::createForMethod(na::zoned::HeuristicPlacer::Config::Method::IDS);\n  cfg.queueCapacity=100;', '''na::zoned::RoutingAwareCompiler::Config cfg;
  cfg.layoutSynthesizerConfig.placerConfig=na::zoned::HeuristicPlacer::Config::createForMethod(na::zoned::HeuristicPlacer::Config::Method::IDS);
  cfg.layoutSynthesizerConfig.placerConfig.queueCapacity=100;
  cfg.logLevel=spdlog::level::warn;''')
s=s.replace('std::mt19937 rng(2026121519);','std::mt19937 rng(2026121520);').replace('rep<4','rep<2')
a=s.index('      try{\n        na::zoned::HeuristicPlacer placer(arch,cfg);')
s=s[:a]+r'''      qc::QuantumComputation circ(n);
      for(const auto& layer:layers)for(const auto& g:layer)circ.cz(g[0],g[1]);
      nlohmann::json row={{"case",bs_case},{"qubits",n},{"method",argv[3]},{"architecture",argv[2]}};
      const auto start=std::chrono::steady_clock::now();
      try{
        na::zoned::RoutingAwareCompiler compiler(arch,cfg);
        auto code=compiler.compile(circ);
        auto valid=code.validate().first;
        row["valid"]=valid;
        row["statistics"]=compiler.getStatistics();
        std::ofstream trace(std::string(argv[1])+"-"+std::to_string(bs_case)+".naviz");trace<<code;
      }catch(const std::exception& e){row["valid"]=false;row["error"]=e.what();}
      row["wall_us"]=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-start).count();
      summary<<row.dump()<<"\n"<<std::flush;
      std::cerr<<row.dump()<<"\n";
    }
  }
}
'''
# Check gate pair type via compiler errors if needed; keep generated code.
cpp=p/'cert_pilot.cpp';cpp.write_text(s);obj=p/'cert_pilot.o';exe=p/'cert_pilot'
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
link_args=shlex.split(next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link_args[link_args.index('-o')+2:]
print('Compiling end-to-end IDS versus applied erasure',flush=True)
subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[min(1,len(cpus)-1)]})
out=root/'results/end-to-end';out.mkdir(exist_ok=True)
for arch in ('original','wide'):
    for mode in ('ids','erasure'):
        print('Running',arch,mode,flush=True)
        subprocess.run([str(exe),str(out/f'{arch}-{mode}.csv'),arch,mode],cwd=build,check=True)
print('End-to-end comparison complete',flush=True)
