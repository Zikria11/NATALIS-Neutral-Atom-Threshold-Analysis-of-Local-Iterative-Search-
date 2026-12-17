from run_v4_profile import *
from statistics import median
base=read(root/'results/v5-exact/stages.csv')
test=read(root/'results/v5-pair/audit.csv')
assert len(base)==len(test)==150
for a,b in zip(base,test):
 assert all(a[k]==b[k] for k in ['case','stage','jobs','ids_cost'])
 if a['complete']=='1':
  opt=float(a['optimum'])
  assert max(float(b['root_bound']),float(b['lower']))<=opt+1e-5 and float(b['upper'])>=opt-1e-5
  assert not int(b['certified']) or float(b['upper'])<=1.05*opt+1e-5
for j in range(1,6):
 pairs=[(a,b) for a,b in zip(base,test) if a['stage']=='gate' and int(a['jobs'])==j]
 print(j,sum(float(b['root_bound'])>float(a['root_bound'])+1e-6 for a,b in pairs),*[round(median(100*(float(p[0]['optimum'])/float(p[i]['root_bound'])-1) for p in pairs),2) for i in [0,1]],*[sum(float(p[0]['ids_cost'])<=1.05*float(p[i]['root_bound']) for p in pairs) for i in [0,1]])
