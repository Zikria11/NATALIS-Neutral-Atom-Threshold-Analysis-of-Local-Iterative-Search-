from run_v4_profile import *
from statistics import median,mean
summary=[]
for name in ['v4-profile','v5-cache','v5-combined']:
 d=root/'results'/name
 suffix='stock' if name=='v4-profile' else 'cache'
 a=[dict(x,circuit=c) for c in cs for x in read(d/f'{c}-50-{suffix}.csv')]
 assert len(a)==76
 if suffix=='stock':base=a
 for x,y in zip(base,a):
  assert all(x[k]==y[k] for k in ['case','circuit','stage','jobs','ids_cost'])
 def gap(x):return 100*(float(x['upper'])/float(x['lower'])-1)
 z=dict(name=name,cert=sum(int(r['certified']) for r in a),changes=[(i,x['circuit'],x['stage'],y['certified']) for i,(x,y) in enumerate(zip(base,a)) if x['certified']!=y['certified']],root_better=sum(float(y['root_bound'])>float(x['root_bound'])+1e-6 for x,y in zip(base,a)),root_worse=sum(float(y['root_bound'])<float(x['root_bound'])-1e-6 for x,y in zip(base,a)),narrowed=sum(gap(y)+.01<gap(x) for x,y in zip(base,a)),widened=sum(gap(y)>gap(x)+.01 for x,y in zip(base,a)),median_gap=median(map(gap,a)),p90_gap=sorted(map(gap,a))[68],mean_reduction=mean(100*(1-float(x['upper'])/float(x['ids_cost'])) for x in a),evaluated=sum(int(x['evaluated']) for x in a),over110=sum(int(x['microseconds'])>55000 for x in a),search_s=sum(int(x['microseconds']) for x in a)/1e6)
 summary.append(z);print(z,flush=True)
(root/'results/processed/v5-candidates.json').write_text(json.dumps(summary,indent=2))
