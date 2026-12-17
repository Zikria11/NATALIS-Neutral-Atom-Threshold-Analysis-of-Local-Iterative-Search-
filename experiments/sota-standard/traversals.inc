    // Each traversal uses the common sound fixed-threshold filter and prefix floor.
    // A goal below the IDS threshold is a refutation, regardless of ordering.
    if(generic_mode>=0){
      struct Found{};
      struct Limit{};
      struct Node{State s{};std::array<int,16> path{};int j=0;float b=0,g=0;};
      const size_t cap=4096;
      Node root;root.b=prefix_bound(0,root.s);
      auto peak=[&](size_t v){r.peak=std::max(r.peak,v);};
      auto partial=[](const State& p){float v=p.look;for(int g=0;g<p.ng;++g)v+=std::sqrt(p.maximum[g]);return v;};
      auto child=[&](const Node&p,int k,Node&q)->bool{
        if((r.generated++&31)==0)poll();
        q=p;if(!q.s.add(t[p.j][k]))return false;
        q.path[p.j]=k;++q.j;
        q.b=std::max(p.b,prefix_bound(q.j,q.s));q.g=partial(q.s);
        if(enough(u,q.b))return false;
        if(q.j==n){
          if(enough(u,q.g))throw std::runtime_error("path bound mismatch");
          r.witness.assign(q.path.begin(),q.path.begin()+n);r.alternative=q.g;throw Found{};
        }
        return true;
      };
      auto cmp=[](const Node&a,const Node&b){return std::tie(a.b,a.path)<std::tie(b.b,b.path);};
      auto successors=[&](const Node&p){
        poll();++r.nodes;std::vector<Node> out;
        for(int k:dom[p.j]){Node q;if(child(p,k,q)){if(out.size()>=cap)throw Limit{};out.push_back(q);}}
        return out;
      };
      auto hval=[](const Node&q){return std::max(0.,double(q.b)-q.g);};
      auto priority=[&](const Node&q,int mode){
        double g=q.g,h=hval(q),w=1.05,C=20.*double(u)/21.;
        switch(mode){
          case 0:return double(q.b); // A*
          case 1:return g+w*h; // WA*
          case 2:return h; // greedy
          case 3:return (g+h+std::sqrt((g+h)*(g+h)+4*w*(w-1)*h*h))/(2*w); // XUP
          case 4:return (g+(2*w-1)*h+std::sqrt((g-h)*(g-h)+4*w*g*h))/(2*w); // XDP
          case 5:return -double(q.j); // fixed threshold focal depth
          case 6:return h==0?-std::numeric_limits<double>::infinity():-(C-g)/h; // potential
          default:return double(q.b);
        }
      };
      auto heapsearch=[&](int mode){
        auto worse=[&](const Node&a,const Node&b){
          double x=priority(a,mode),y=priority(b,mode);
          if(x!=y)return x>y;
          if(a.j!=b.j)return a.j<b.j;
          return a.path>b.path;
        };
        std::vector<Node> open{root};peak(open.size());
        while(!open.empty()){
          poll();std::pop_heap(open.begin(),open.end(),worse);Node p=open.back();open.pop_back();
          ++r.nodes;
          for(int k:dom[p.j]){
            Node q;if(!child(p,k,q))continue;
            if(open.size()>=cap)throw Limit{};
            open.push_back(q);std::push_heap(open.begin(),open.end(),worse);
            peak(open.size());
          }
        }
        return true;
      };

      auto multi=[&](int mode){
        std::vector<Node> open{root};peak(1);size_t iterations=0;
        const double C=20.*double(u)/21.;
        while(!open.empty()){
          poll();size_t best=0;float fmin=open[0].b;
          for(const auto&q:open)fmin=std::min(fmin,q.b);
          int turn=int(iterations++%3);
          auto rank=[&](const Node&q){
            double g=q.g,h=hval(q),est=g+1.1*h;
            // EES/BEES-style order with an explicitly fixed, untrained
            // inflated estimate. Dynamic potential and optimistic
            // two-policy order still use the true threshold for pruning.
            if(mode==17){
              if(turn==0)return std::tuple{0.,double(q.b),-double(q.j)};
              if(turn==1)return std::tuple{0.,est,-double(q.j)};
              return std::tuple{est<=C?0.:1.,-double(q.j),est};
            }
            if(mode==18)return std::tuple{est<=C?0.:1.,est<=C?-double(q.j):double(q.b),est};
            if(mode==19)return std::tuple{0.,h==0?-std::numeric_limits<double>::infinity():-(1.05*fmin-g)/h,-double(q.j)};
            return std::tuple{0.,turn==0?double(q.b):g+2*h,-double(q.j)};
          };
          for(size_t i=1;i<open.size();++i)if(rank(open[i])<rank(open[best]))best=i;
          Node p=open[best];open[best]=open.back();open.pop_back();++r.nodes;
          for(int k:dom[p.j]){
            Node q;if(!child(p,k,q))continue;
            if(open.size()>=cap)throw Limit{};
            open.push_back(q);peak(open.size());
          }
        }
        return true;
      };
      auto ida=[&](bool weighted){
        auto rank=[&](const Node&q){return weighted?priority(q,1):double(q.b);};
        double limit=rank(root);
        while(true){
          poll();double next=std::numeric_limits<double>::infinity();
          auto visit=[&](auto&& self,const Node&p)->void{
            poll();++r.nodes;peak(p.j+1);
            for(int k:dom[p.j]){
              Node q;if(!child(p,k,q))continue;
              auto v=rank(q);
              if(v>limit){next=std::min(next,v);continue;}
              self(self,q);
            }
          };
          visit(visit,root);
          if(!std::isfinite(next))return true;
          if(next<=limit)throw std::runtime_error("contour failed");
          limit=next;
        }
      };
      auto recursive_best=[&](){
        const float inf=std::numeric_limits<float>::infinity();
        auto visit=[&](auto&& self,Node p,float limit,size_t held)->float{
          auto v=successors(p);peak(held+v.size()+1);if(held+v.size()>cap)throw Limit{};
          while(!v.empty()){
            poll();std::sort(v.begin(),v.end(),cmp);float best=v[0].b;
            if(best>limit)return best;
            float alt=v.size()>1?v[1].b:inf;
            float b=self(self,v[0],std::min(limit,alt),held+v.size());
            if(!std::isfinite(b))v.erase(v.begin());
            else {if(b<=best)throw std::runtime_error("RBFS backup failed");v[0].b=b;}
          }
          return inf;
        };
        return !std::isfinite(visit(visit,root,inf,0));
      };
      auto beamsearch=[&](int mode){
        // Complete beam slices regenerate all later slices. BULB limits the count
        // of non-first slices; CABS widens and never certifies discarded branches.
        using Key=std::tuple<float,size_t,int>;
        using Item=std::pair<Key,Node>;using Beam=std::vector<Item>;
        auto less=[](const Item&a,const Item&b){return a.first<b.first;};
        const Key start{-std::numeric_limits<float>::infinity(),0,-1};
        Beam initial{{Key{root.b,0,0},root}};
        auto slice=[&](const Beam& beam,Key cursor,size_t width,size_t held){
          Beam kept;
          for(size_t i=0;i<beam.size();++i){
            const Node&p=beam[i].second;++r.nodes;poll();
            for(int k:dom[p.j]){
              Node q;if(!child(p,k,q))continue;
              Key key{q.b,i,k};if(key<=cursor)continue;
              if(kept.size()==width+1&&key>=kept.front().first)continue;
              kept.emplace_back(key,q);std::push_heap(kept.begin(),kept.end(),less);
              if(kept.size()>width+1){std::pop_heap(kept.begin(),kept.end(),less);kept.pop_back();}
              peak(held+beam.size()+kept.size());if(held+beam.size()+kept.size()>cap+2)throw Limit{};
            }
          }
          std::sort(kept.begin(),kept.end(),less);return kept;
        };
        if(mode==2){
          for(size_t w=16;w<=2048;w*=2){
            Beam beam=initial;bool lost=false;
            while(!beam.empty()){
              auto k=slice(beam,start,w,0);
              if(k.size()>w){lost=true;k.pop_back();}
              beam=std::move(k);
            }
            if(!lost)return true;
          }
          return false;
        }
        auto visit=[&](auto&& self,const Beam& beam,int budget,size_t held)->bool{
          Key cursor=start;bool complete=true;int ix=0;
          while(true){
            auto k=slice(beam,cursor,16,held);
            if(k.empty())return complete;
            bool more=k.size()>16;if(more)k.pop_back();
            if(mode==1&&ix>0&&budget==0)return false;
            cursor=k.back().first;
            if(!self(self,k,budget-(mode==1&&ix>0?1:0),held+beam.size()))complete=false;
            if(!more)return complete;
            ++ix;
          }
        };
        if(mode==0)return visit(visit,initial,n,0);
        for(int d=0;d<=n;++d)if(visit(visit,initial,d,0))return true;
        return false;
      };
      auto sma=[&](size_t memory,bool depth_cull){
        // Tree SMA-style regeneration with per-parent backed-up forgotten slots.
        // Resident state cap, not a total byte bound. Batch expansion is transient.
        const float inf=std::numeric_limits<float>::infinity();
        struct Rec{Node node;int par=-1,opt=-1,kids=0;bool expanded=false;std::vector<std::pair<int,float>> forgotten;};
        std::map<int,Rec> live;live.emplace(0,Rec{root});int serial=1;
        auto pending=[&](const Rec&q){if(!q.expanded)return q.node.b;float b=inf;for(auto x:q.forgotten)b=std::min(b,x.second);return b;};
        auto reap=[&](int id){
          while(id!=0){auto it=live.find(id);if(it==live.end())break;auto&q=it->second;
            if(q.kids||std::isfinite(pending(q)))break;
            int par=q.par;live.erase(it);--live.at(par).kids;id=par;
          }
        };
        while(true){
          poll();int id=-1;std::tuple<float,int,int> best{inf,0,0};
          for(auto&[i,q]:live)if(std::isfinite(pending(q))){
            auto key=std::tuple{pending(q),-q.node.j,i};if(key<best){best=key;id=i;}
          }
          if(id<0)return true;
          auto&q=live.at(id);
          std::vector<std::pair<int,float>> todo;
          if(q.expanded)todo=std::move(q.forgotten);
          else for(int k:dom[q.node.j])todo.emplace_back(k,q.node.b);
          q.forgotten.clear();q.expanded=true;++r.nodes;
          for(auto[k,old]:todo){
            Node w;if(!child(q.node,k,w))continue;
            w.b=std::max(w.b,old);
            if(enough(u,w.b))continue;
            live.emplace(serial++,Rec{w,id,k});++q.kids;
            peak(live.size());if(live.size()>cap)throw Limit{};
          }
          reap(id);
          while(live.size()>memory){
            poll();int victim=-1;std::tuple<double,int,int> worst{-std::numeric_limits<double>::infinity(),0,0};
            int protectedId=-1;std::tuple<float,int,int> minKey{inf,0,0};
            for(auto&[i,v]:live)if(std::isfinite(pending(v))){
              auto key=std::tuple{pending(v),-v.node.j,i};if(key<minKey){minKey=key;protectedId=i;}
            }
            for(auto&[i,v]:live)if(i!=0&&i!=protectedId&&!v.kids&&std::isfinite(pending(v))){
              double score=pending(v);if(depth_cull)score/=std::log(v.node.j+std::exp(1.));
              auto key=std::tuple{score,depth_cull?-v.node.j:-v.node.j,i};
              if(key>worst){worst=key;victim=i;}
            }
            if(victim<0)throw Limit{};
            auto&v=live.at(victim);int par=v.par;float b=pending(v);int opt=v.opt;live.erase(victim);
            --live.at(par).kids;live.at(par).forgotten.emplace_back(opt,b);
          }
        }
      };
      try{
        if(enough(u,root.b)){prove("prefix");return r;}
        bool complete=false;
        if(generic_mode<=6)complete=heapsearch(generic_mode);
        else if(generic_mode<=8)complete=ida(generic_mode==8);
        else if(generic_mode==9)complete=recursive_best();
        else if(generic_mode<=12)complete=beamsearch(generic_mode-10);
        else if(generic_mode<=16)complete=sma(generic_mode%2==1?100:1000,generic_mode>=15);
        else if(generic_mode<=20)complete=multi(generic_mode);
        else throw std::runtime_error("unknown mode");
        if(complete)prove("tree");
        else r.why="incomplete";
      }catch(const Found&){r.status="refuted";r.why="witness";}
       catch(const Limit&){r.why="memory";}
      return r;
    }
