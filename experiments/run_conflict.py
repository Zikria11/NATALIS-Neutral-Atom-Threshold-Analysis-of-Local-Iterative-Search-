from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/conflict'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/validation-restored/cert_pilot.cpp').read_text()
# A universal root bound: in each movement group source rows/columns map
# injectively to target rows/columns. Apply weighted pigeonhole inequalities
# to the mandatory moving atoms, relaxing all gate coupling and collisions.
code=r"""
    const auto conflictRoot=[&]()->float{
      struct Move {unsigned sr,sc; float d;};
      std::vector<Move> moves;
      std::set<unsigned> rows,cols;
      float look=0;
      for(const auto& job:JOBS){
        float h=std::numeric_limits<float>::infinity();
        MAKE_MOVES
        for(const auto& o:job.options)h=std::min(h,o.lookaheadCost);
        if(!std::isfinite(h))return 0.F;
        look+=h;
      }
      std::vector<float> thresholds;
      for(auto m:moves)if(m.d>0)thresholds.push_back(m.d);
      std::sort(thresholds.begin(),thresholds.end(),std::greater<float>());
      thresholds.erase(std::unique(thresholds.begin(),thresholds.end()),thresholds.end());
      std::vector<float> weights;
      for(float t:thresholds){
        std::set<unsigned> sr,sc;
        for(auto m:moves)if(m.d>=t){sr.insert(m.sr);sc.insert(m.sc);}
        size_t k=0;
        if(!rows.empty())k=std::max(k,(sr.size()+rows.size()-1)/rows.size());
        if(!cols.empty())k=std::max(k,(sc.size()+cols.size()-1)/cols.size());
        while(weights.size()<k)weights.push_back(t);
      }
      // Exact arithmetic proof uses order statistics; allow conservative
      // roundoff for the float objective (nonnegative finite terms).
      double v=double(look);
      for(float w:weights)v+=std::sqrt(double(w));
      const double margin=1.0-4.0*double(moves.size()+1)*std::numeric_limits<float>::epsilon();
      return float(std::max(0.0,v*margin));
    }();
"""
gate=r"""
        for(size_t a=0;a<2;++a){
          float d=std::numeric_limits<float>::infinity();
          for(const auto& o:job.options){
            d=std::min(d,o.distance[a]);rows.insert(o.sites[a][0]);cols.insert(o.sites[a][1]);
          }
          if(!std::isfinite(d))return 0.F;
          moves.push_back({job.currentSites[a][0],job.currentSites[a][1],d});
        }
"""
atom=r"""
        float d=std::numeric_limits<float>::infinity();bool reuse=false;
        for(const auto& o:job.options){
          if(o.reuse){reuse=true;continue;}
          d=std::min(d,o.distance);rows.insert(o.site[0]);cols.insert(o.site[1]);
        }
        if(!reuse){
          if(!std::isfinite(d))return 0.F;
          moves.push_back({job.currentSite[0],job.currentSite[1],d});
        }
"""
for typ,jobs,body in [('GateNode','gateJobs',gate),('AtomNode','atomJobs',atom)]:
 i=s.index('    const auto strong=',s.index('using N='+typ+';'))
 s=s[:i]+code.replace('JOBS',jobs).replace('MAKE_MOVES',body)+s[i:]
 i=s.index('return std::max(cost(p),b);',i)
 s=s[:i]+s[i:].replace('return std::max(cost(p),b);','return std::max({cost(p),b,conflictRoot});',1)
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1]);libs=link_args[link_args.index('-o')+2:]
print('Compiling conflict capacity prototype',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running paired conflict ablation',flush=True)
subprocess.run([str(exe),str(root/'results/conflict-cert.csv')],cwd=build,check=True)
print('Conflict run complete',flush=True)
