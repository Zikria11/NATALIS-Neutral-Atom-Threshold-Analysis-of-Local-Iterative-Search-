from pathlib import Path
import shlex,subprocess,os
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
p=root/'build/standard-comparison';p.mkdir(exist_ok=True)
s=(root/'build/heldout-erasure/cert_pilot.cpp').read_text()
s=s.replace('static std::ofstream bs_csv;','static std::ofstream bs_csv, standard_csv;')
s=s.replace('bs_csv.open(argv[1]); if(!bs_csv)return 3;','''bs_csv.open(argv[1]); if(!bs_csv)return 3;
  standard_csv.open(std::string(argv[1])+".standard.csv");if(!standard_csv)return 3;
  standard_csv<<std::setprecision(10)<<"case,stage,jobs,algorithm,budget,upper,lower,certified,expansions,generated,peak_frontier,microseconds,status\\n";''')
for typ,jobs,stage in [('GateNode','gateJobs','gate'),('AtomNode','atomJobs','storage')]:
    start=s.index('  std::shared_ptr<const '+typ+'> node;')
    end=s.index('  // Baseline IDS incumbent',start)
    t=s[start:end]
    t=t.replace('  switch (config_.method) {','''  size_t nativeExp=0,nativeGen=0;
  const auto nativeStart=std::chrono::steady_clock::now();
  switch (config_.method) {''')
    t=t.replace('[&'+jobs+'](const auto& node) { return getNeighbors('+jobs+', node); },','[&](const auto& node) { ++nativeExp;auto v=getNeighbors('+jobs+',node);nativeGen+=v.size();return v; },',1)
    t+='''  auto nativeUs=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-nativeStart).count();
  standard_csv<<bs_case<<",STAGE,"<<nJobs<<",IDS,0,"<<getCost(*node)<<",nan,0,"<<nativeExp<<","<<nativeGen<<",nan,"<<nativeUs<<",ok\\n"<<std::flush;
  {
    const auto began=std::chrono::steady_clock::now();
    size_t ex=0,gen=0;
    float val=std::numeric_limits<float>::infinity();std::string status="ok";
    try{
      auto ans=aStarTreeSearch<TYPE>(
        std::make_shared<const TYPE>(),
        [&](const auto& p){++ex;auto v=getNeighbors(JOBS,p);gen+=v.size();return v;},
        [nJobs](const auto& p){return isGoal(nJobs,p);},
        [](const auto& p){return getCost(p);},
        [&](const auto& p){return getHeuristic(JOBS,0.8F,0.2F,scaleFactors,p);},50000);
      val=getCost(*ans);
    }catch(const std::exception& e){status="failed";std::cerr<<"Astar: "<<e.what()<<"\\n";}
    auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
    standard_csv<<bs_case<<",STAGE,"<<nJobs<<",upstream_astar,0,"<<val<<",nan,0,"<<ex<<","<<gen<<",nan,"<<us<<","<<status<<"\\n"<<std::flush;
  }
'''.replace('STAGE',stage).replace('TYPE',typ).replace('JOBS',jobs)
    s=s[:start]+t+s[end:]
    start=s.index('using N='+typ+';',start)
    i=s.index('    for(bool useStrong:',start)
    s=s[:i]+'''    // Standard best-first and weighted A* tree search, identical IDS incumbent.
    for(double w:{1.0,1.05})for(size_t budget:{size_t(100),size_t(1000)}){
      const auto began=std::chrono::steady_clock::now();
      struct Item{double key;float lb;size_t seq;Ptr p;};
      auto cmp=[](const Item&a,const Item&b){return a.key==b.key?a.seq>b.seq:a.key>b.key;};
      std::vector<Item> open;size_t seq=0,ex=0,gen=0,peak=0;
      float U=original,unresolved=std::numeric_limits<float>::infinity();
      auto enough=[](float u,float l){return std::isfinite(u)&&20.0*double(u)<=21.0*double(l);};
      auto push=[&](Ptr p,float lb){
        if(enough(U,lb)){unresolved=std::min(unresolved,lb);return;}
        double g=cost(*p);
        double k=w==1.0?double(lb):g+w*(double(lb)-g);
        open.push_back({k,lb,seq++,std::move(p)});std::push_heap(open.begin(),open.end(),cmp);
        peak=std::max(peak,open.size());
      };
      push(root,strong(*root));
      while(!open.empty()&&ex<budget&&open.size()<50000){
        std::pop_heap(open.begin(),open.end(),cmp);auto t=std::move(open.back());open.pop_back();
        if(enough(U,t.lb)){unresolved=std::min(unresolved,t.lb);continue;}
        if(isGoal(nJobs,*t.p)){U=std::min(U,cost(*t.p));continue;}
        ++ex;auto v=getNeighbors(JOBS,t.p);gen+=v.size();
        for(auto& c:v){float lb=strong(*c);push(std::move(c),lb);}
      }
      for(const auto& t:open)unresolved=std::min(unresolved,t.lb);
      float L=std::min(U,unresolved);
      auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
      standard_csv<<bs_case<<",STAGE,"<<nJobs<<","<<(w==1.0?"best_bound":"weighted_astar")<<","<<budget<<","<<U<<","<<L<<","<<enough(U,L)<<","<<ex<<","<<gen<<","<<peak<<","<<us<<","<<(open.size()>=50000?"frontier_limit":"ok")<<"\\n"<<std::flush;
    }
'''.replace('JOBS',jobs).replace('STAGE',stage)+s[i:]
# New output files, original diagnostic inputs. No changes to upstream.
cpp=p/'cert_pilot.cpp';cpp.write_text(s);obj=p/'cert_pilot.o';exe=p/'cert_pilot'
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
link_args=shlex.split(next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link_args[link_args.index('-o')+2:]
print('Compiling standard comparison',flush=True)
subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
for arch in ('original','wide'):
    print('Running',arch,flush=True)
    subprocess.run([str(exe),str(root/'results'/f'standard-{arch}-erasure.csv'),arch],cwd=build,check=True)
print('Standard comparison complete',flush=True)
