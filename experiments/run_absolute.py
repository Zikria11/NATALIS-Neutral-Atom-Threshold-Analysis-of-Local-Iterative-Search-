from pathlib import Path
import shlex, subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
pilot=root/'build/absolute'
pilot.mkdir(parents=True,exist_ok=True)
s=(root/'build/erasure/cert_pilot.cpp').read_text()
# Construct only mask-permitted feasible children, with original ordering.
direct=(root/'build/selective/cert_pilot.cpp').read_text()
for typ,jobs in [('GateNode','gateJobs'),('AtomNode','atomJobs')]:
    d=direct.index('    const auto directChild=',direct.index('using N='+typ+';'))
    e=direct.index('    const auto strong=',d)
    i=s.index('    const auto strong=',s.index('using N='+typ+';'))
    s=s[:i]+direct[d:e]+s[i:]
    old='for(auto& c:getNeighbors('+jobs+',p)){if(useStrong&&!mask[p->level][c->option]){++skipped;continue;} float cb=lower(*c); ++evaluated; children.emplace_back(cb,std::move(c));}'
    invalid=('if(p->consumedFreeSites.contains(o.sites[0])||p->consumedFreeSites.contains(o.sites[1]))continue;' if typ=='GateNode' else 'if(!o.reuse&&p->consumedFreeSites.contains(o.site))continue;')
    new="""for(size_t id=0;id<JOBS[p->level].options.size();++id){
            const auto& o=JOBS[p->level].options[id];
            INVALID
            if(useStrong&&!mask[p->level][id]){++skipped;continue;}
            auto c=directChild(p,uint16_t(id));
            float cb=lower(*c);++evaluated;children.emplace_back(cb,std::move(c));
          }""".replace('JOBS',jobs).replace('INVALID',invalid)
    assert s.count(old)==1
    s=s.replace(old,new)
generated=pilot/'cert_pilot.cpp';generated.write_text(s)
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
compile_line=next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x)
args=shlex.split(compile_line)
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
obj=pilot/'cert_pilot.o';exe=pilot/'cert_pilot'
link_line=next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x)
link_args=shlex.split(link_line.split(' && ')[1]);libs=link_args[link_args.index('-o')+2:]
print('Compiling Almighty absolute erasure',flush=True)
subprocess.run([args[0],*flags,'-c',str(generated),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
print('Running frozen validation suite',flush=True)
subprocess.run([str(exe),str(root/'results/absolute-cert.csv')],cwd=build,check=True)
print('Absolute run complete',flush=True)
