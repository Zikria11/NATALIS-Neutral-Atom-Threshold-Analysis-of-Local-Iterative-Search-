from pathlib import Path
import subprocess,shlex
root=Path(__file__).resolve().parents[1]
work=root/'build/v5-cache'
build=root/'build/baseline'
s=(root/'build/deadline-guard/paper.cpp').read_text()
for jobs,illegal in [('gateJobs','p.consumedFreeSites.contains(o.sites[0]) || p.consumedFreeSites.contains(o.sites[1])'),('atomJobs','!o.reuse && p.consumedFreeSites.contains(o.site)')]:
 pos=s.index('const auto strong=',s.index('const auto strong=')+1) if jobs=='atomJobs' else s.index('const auto strong=')
 end=s.index('    for(bool useStrong:',pos)
 orig=s[pos:end]
 cached=orig.replace('auto strong=', 'auto cached=')
 a=cached.index('        for(const auto& o:')
 b=cached.index('        if(md==',a)
 cached=cached[:a]+'''
        const auto& opts=JOBS[j].options;
        const auto legal=[&](const auto& o){return !(ILLEGAL);};
        auto& w=mins[j];
        poll();
        if(w.ready && legal(opts[w.di]) && legal(opts[w.hi])){
          md=w.d;mh=w.h;++hits;
        }else{
          size_t di=0,hi=0;
          const N& q=w.ready?p:*p.parent;
          for(size_t i=0;i<opts.size();++i){
            poll();const auto& o=opts[i];
            if(BLOCK)continue;
            const float d=DIST;
            if(!std::isfinite(d)||d<0||!std::isfinite(o.lookaheadCost)||o.lookaheadCost<0)throw std::runtime_error("invalid option cost");
            if(d<md){md=d;di=i;}
            if(o.lookaheadCost<mh){mh=o.lookaheadCost;hi=i;}
          }
          if(!w.ready && md<std::numeric_limits<float>::max()){
            w={true,di,hi,md,mh};
            if(!legal(opts[di])||!legal(opts[hi])){
              md=mh=std::numeric_limits<float>::max();
              for(const auto& o:opts){poll();if(!legal(o))continue;md=std::min(md,float(DIST));mh=std::min(mh,o.lookaheadCost);}
            }
          }
        }
'''.replace('JOBS',jobs).replace('ILLEGAL',illegal).replace('BLOCK',illegal.replace('p.','q.')).replace('DIST','std::max(o.distance[0],o.distance[1])' if jobs=='gateJobs' else '(o.reuse?0.F:float(o.distance))')+cached[b:]
 s=s[:end]+'''    struct Witness{bool ready=false;size_t di=0,hi=0;float d=0,h=0;};
    std::vector<Witness> mins;
    size_t hits=0,verified=0;
    const bool verify=std::getenv("BS_VERIFY_CACHE")!=nullptr;
    '''+cached+s[end:]
s=s.replace('++expansions;','++expansions;mins.assign(nJobs,Witness{});')
s=s.replace('float cb=std::max(t.b,lower(*c));++evaluated;', '''float v=cached(*c);
              if(verify){if(v!=lower(*c))throw std::runtime_error("cache mismatch");++verified;}
              float cb=std::max(t.b,v);++evaluated;''')
s=s.replace('<<evicted<<','<<evicted<<","<<hits<<","<<verified<<').replace('epochs,replayed,evicted','epochs,replayed,evicted,hits,verified')
assert s.count('mins.assign')==2 and s.count('auto cached=')==2
cpp=work/'paper.cpp';cpp.write_text(s);obj=work/'paper.o';exe=work/'paper'
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x));flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1]);libs=link[link.index('-o')+2:]
print('Compiling cache',flush=True);subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True);subprocess.run([link[0],'-O3','-flto=2',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
