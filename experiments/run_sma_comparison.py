from pathlib import Path
import shlex,subprocess,os
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
p=root/'build/sma-comparison';p.mkdir(exist_ok=True)
s=(root/'build/heldout-erasure/cert_pilot.cpp').read_text()
direct=(root/'build/selective/cert_pilot.cpp').read_text()
code=r"""
    // Tree SMA* adaptation: incremental successors and retained forgotten bounds.
    for(size_t cap:{size_t(100),size_t(1000)})for(size_t millis:{size_t(10),size_t(50)}){
      const auto began=std::chrono::steady_clock::now();
      const auto deadline=began+std::chrono::milliseconds(millis);
      const float inf=std::numeric_limits<float>::infinity();
      float U=original;
      auto enough=[](float u,float l){return std::isfinite(u)&&20.0*double(u)<=21.0*double(l);};
      struct Rec;
      struct Slot{size_t option;float b;Rec* child=nullptr;bool seen=false;};
      struct Rec{Ptr state;float f;Rec* parent;size_t parentSlot;size_t serial;bool expanded=false;std::vector<Slot> slots;};
      std::vector<std::unique_ptr<Rec>> live(cap+1);
      size_t used=1,peak=1,serial=1,exp=0,gen=0,evictions=0,replays=0,peakSlots=0,steps=0;
      live[0]=std::make_unique<Rec>(Rec{root,strong(*root),nullptr,0,0});
      Rec* r=live[0].get();
      auto backup=[&](Rec* q){
        while(q){
          if(q->expanded){
            float b=inf;
            for(const auto& sl:q->slots)b=std::min(b,sl.child?sl.child->f:sl.b);
            q->f=std::max(q->f,b);
          }
          if(q->parent)q->parent->slots[q->parentSlot].b=q->f;
          q=q->parent;
        }
      };
      while(!enough(U,r->f)&&std::chrono::steady_clock::now()<deadline){
        Rec* best=nullptr;size_t which=0;
        float bf=inf;
        for(const auto& owner:live)if(owner){
          Rec* q=owner.get();
          auto offer=[&](float b,size_t i){
            if(!std::isfinite(b)||enough(U,b))return;
            if(!best||b<bf||(b==bf&&(q->state->level>best->state->level||
              (q->state->level==best->state->level&&q->serial>best->serial)))){best=q;bf=b;which=i;}
          };
          if(!q->expanded)offer(q->f,0);
          else for(size_t i=0;i<q->slots.size();++i)if(!q->slots[i].child)offer(q->slots[i].b,i);
        }
        if(!best)break;
        ++steps;
        if(!best->expanded){
          ++exp;best->expanded=true;
          for(size_t id=0;id<JOBS[best->state->level].options.size();++id){
            const auto& o=JOBS[best->state->level].options[id];
            INVALID
            best->slots.push_back({id,best->f});
          }
          backup(best);
        }else{
          auto& sl=best->slots[which];
          if(sl.seen)++replays;
          sl.seen=true;++gen;
          auto c=directChild(best->state,uint16_t(sl.option));
          float b=std::max(sl.b,strong(*c));sl.b=b;
          if(isGoal(nJobs,*c)){U=std::min(U,cost(*c));sl.b=inf;backup(best);}
          else if(enough(U,b)){backup(best);}
          else{
            size_t id=0;while(live[id])++id;
            live[id]=std::make_unique<Rec>(Rec{std::move(c),b,best,which,serial++});
            sl.child=live[id].get();++used;peak=std::max(peak,used);backup(best);
            if(used>cap){
              size_t worst=live.size();
              for(size_t k=1;k<live.size();++k)if(live[k]){
                Rec* q=live[k].get();
                if(std::any_of(q->slots.begin(),q->slots.end(),[](const Slot& a){return a.child!=nullptr;}))continue;
                if(worst==live.size()||q->f>live[worst]->f||
                   (q->f==live[worst]->f&&q->state->level<live[worst]->state->level)||
                   (q->f==live[worst]->f&&q->state->level==live[worst]->state->level&&q->serial<live[worst]->serial))worst=k;
              }
              if(worst==live.size())throw std::runtime_error("no leaf to evict");
              Rec* q=live[worst].get();Rec* parent=q->parent;
              auto& back=parent->slots[q->parentSlot];back.b=q->f;back.child=nullptr;
              live[worst].reset();--used;++evictions;backup(parent);
            }
          }
        }
        size_t slots=0;for(const auto& q:live)if(q)slots+=q->slots.size();
        peakSlots=std::max(peakSlots,slots);
      }
      float L=std::min(U,r->f);
      auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
      bs_csv<<bs_case<<",STAGE,"<<nJobs<<",sma_tree,"<<cap<<","<<millis<<","<<original<<","<<U<<","<<L<<","<<enough(U,L)<<","<<exp<<","<<gen<<","<<peak<<","<<peakSlots<<","<<evictions<<","<<replays<<","<<steps<<","<<us<<"\n"<<std::flush;
    }
"""
for typ,jobs,stage in [('GateNode','gateJobs','gate'),('AtomNode','atomJobs','storage')]:
    d=direct.index('    const auto directChild=',direct.index('using N='+typ+';'))
    e=direct.index('    const auto strong=',d)
    i=s.index('    const auto strong=',s.index('using N='+typ+';'))
    s=s[:i]+direct[d:e]+s[i:]
    a=s.index('    for(bool useStrong:',i)
    b=s.index('  //===',a)
    end=s.rfind('  }',a,b)
    invalid=('if(best->state->consumedFreeSites.contains(o.sites[0])||best->state->consumedFreeSites.contains(o.sites[1]))continue;' if typ=='GateNode' else 'if(!o.reuse&&best->state->consumedFreeSites.contains(o.site))continue;')
    s=s[:a]+code.replace('JOBS',jobs).replace('STAGE',stage).replace('INVALID',invalid)+s[end:]
a=s.index('  bs_csv<<std::setprecision(10)<<"case,stage,');b=s.index('\n',a)
s=s[:a]+r'  bs_csv<<std::setprecision(10)<<"case,stage,jobs,algorithm,cap,millis,ids_cost,upper,lower,certified,expansions,generated,peak_states,peak_slots,evictions,replays,steps,microseconds\n";'+s[b:]
cpp=p/'cert_pilot.cpp';cpp.write_text(s);obj=p/'cert_pilot.o';exe=p/'cert_pilot'
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
link_args=shlex.split(next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link_args[link_args.index('-o')+2:]
print('Compiling SMA tree comparator',flush=True)
subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
# Use a different CPU from the current linear comparison when available.
cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[min(1,len(cpus)-1)]})
for arch in ('original','wide'):
    print('Running',arch,flush=True)
    subprocess.run([str(exe),str(root/'results'/f'sma-{arch}.csv'),arch],cwd=build,check=True)
print('SMA tree comparison complete',flush=True)
