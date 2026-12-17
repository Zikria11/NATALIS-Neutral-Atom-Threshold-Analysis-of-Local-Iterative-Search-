import csv,json,math,statistics as st,collections,random
from pathlib import Path
root=Path(__file__).resolve().parents[1];res=root/'results'
out=res/'processed';out.mkdir(exist_ok=True)
def percentile(x,p):
 x=sorted(x);i=(len(x)-1)*p;j=int(i);return x[j]+(x[min(j+1,len(x)-1)]-x[j])*(i-j)
def read(p):return list(csv.DictReader(p.open()))
def records():
 d=collections.defaultdict(dict)
 for arch in ('original','wide'):
  for file in ('timed-erasure','focal','sma','smaplus','beam','dswa'):
   counts=collections.Counter()
   for x in read(res/f'{file}-{arch}.csv'):
    budget=int(x.get('millis',x.get('budget','0')))
    name=x.get('algorithm','erasure')
    if file in ('sma','smaplus'):name+='-'+x['cap']
    cfg=(name,budget)
    counts[cfg]+=1
    key=(arch,counts[cfg])
    d[cfg][key]=x
 return d
d=records()
assert all(len(v)==240 for v in d.values())
ref=d[('erasure',50)]
for v in d.values():
 for key,x in v.items():
  y=ref[key]
  assert all(x[k]==y[k] for k in ('case','stage','jobs','ids_cost')),(key,x,y)
def metrics(z,budget):
 u=[float(x['upper']) for x in z];l=[float(x['lower']) for x in z];base=[float(x['ids_cost']) for x in z]
 times=[int(x['microseconds'])/1000 for x in z]
 ratios=[a/b for a,b in zip(u,base)]
 gaps=[100*(a/b-1) if b>0 else (0 if a==0 else math.inf) for a,b in zip(u,l)]
 peak=[int(x.get('peak_pending',x.get('peak_frontier',x.get('peak_states',0)))) for x in z]
 return dict(n=len(z),cert=sum(int(x['certified']) for x in z),improved=sum(a<b-1e-6 for a,b in zip(u,base)),worse=sum(a>b+1e-6 for a,b in zip(u,base)),mean_cost_reduction_pct=100*(1-st.mean(ratios)),geomean_cost_ratio=math.exp(st.mean(math.log(r) for r in ratios)),median_cost_reduction_pct=100*(1-st.median(ratios)),p90_cost_reduction_pct=percentile([100*(1-r) for r in ratios],.90),median_gap_pct=st.median(gaps),p90_gap_pct=percentile(gaps,.90),mean_gap_pct=st.mean(gaps),total_s=sum(times)/1000,median_ms=st.median(times),p95_ms=percentile(times,.95),max_ms=max(times),over_budget=sum(t>budget for t in times),over_110pct=sum(t>1.1*budget for t in times),expansions=sum(int(x['expansions']) for x in z),median_retained_proxy=st.median(peak),max_retained_proxy=max(peak))
summary={}
for budget in (10,50):
 m={name:metrics(list(v.values()),budget) for (name,b),v in d.items() if b==budget}
 # No retained-state proxy in Pareto calculation: definitions differ.
 objectives=('cert','mean_cost_reduction_pct','median_gap_pct','p90_gap_pct','total_s','p95_ms')
 def vec(x):return (-x['cert'],-x['mean_cost_reduction_pct'],x['median_gap_pct'],x['p90_gap_pct'],x['total_s'],x['p95_ms'])
 def dominates(a,b):return all(i<=j for i,j in zip(a,b)) and any(i<j for i,j in zip(a,b))
 for name,x in m.items():
  x['dominated_by']=[k for k,y in m.items() if k!=name and dominates(vec(y),vec(x))]
  x['pareto']=not x['dominated_by']
  if name!='erasure':
   pairs=[(d[('erasure',budget)][k],r) for k,r in d[(name,budget)].items()]
   x['erasure_better_cost']=sum(float(a['upper'])<float(b['upper'])-1e-6 for a,b in pairs)
   x['erasure_worse_cost']=sum(float(a['upper'])>float(b['upper'])+1e-6 for a,b in pairs)
   x['erasure_only_cert']=sum(a['certified']=='1' and b['certified']=='0' for a,b in pairs)
   x['comparator_only_cert']=sum(a['certified']=='0' and b['certified']=='1' for a,b in pairs)
   # Cluster bootstrap resamples circuit ID, keeping both architectures and all stages.
   clusters=collections.defaultdict(list)
   for a,b in pairs:clusters[int(a['case'])].append((a,b))
   rng=random.Random(20261215)
   vals=[(sum(int(a['certified'])-int(b['certified']) for a,b in z),sum(100*(float(b['upper'])-float(a['upper']))/float(a['ids_cost']) for a,b in z),len(z)) for z in clusters.values()]
   boot=[]
   for _ in range(3000):
    sample=rng.choices(vals,k=len(vals));n=sum(t[2] for t in sample)
    boot.append((100*sum(t[0] for t in sample)/n,sum(t[1] for t in sample)/n))
   x['erasure_cert_diff_pp_ci95']=[percentile([z[0] for z in boot],p) for p in (.025,.975)]
   x['erasure_cost_reduction_diff_pp_ci95']=[percentile([z[1] for z in boot],p) for p in (.025,.975)]
 summary[str(budget)]=m
 print('BUDGET',budget)
 for name,x in sorted(m.items(),key=lambda z:-z[1]['cert']):
  print(name,'cert',x['cert'],'mean_reduction',round(x['mean_cost_reduction_pct'],3),'median_gap',round(x['median_gap_pct'],3),'p90_gap',round(x['p90_gap_pct'],3),'runtime_s',round(x['total_s'],3),'p95_ms',round(x['p95_ms'],3),'peak_proxy',x['max_retained_proxy'],'pareto',x['pareto'],'dominated_by',x['dominated_by'])
 print('SMA+ comparison',m['sma_plus_tree-1000'].get('erasure_cert_diff_pp_ci95'),m['sma_plus_tree-1000'].get('erasure_cost_reduction_diff_pp_ci95'))
(out/'multiobjective-summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
with (out/'multiobjective-summary.csv').open('w') as f:
 fields=['budget_ms','algorithm','cert','improved','worse','mean_cost_reduction_pct','median_gap_pct','p90_gap_pct','total_s','median_ms','p95_ms','max_ms','over_110pct','expansions','max_retained_proxy','pareto','dominated_by']
 w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader()
 for b,m in summary.items():
  for name,x in m.items():w.writerow(dict(budget_ms=b,algorithm=name,**x))
