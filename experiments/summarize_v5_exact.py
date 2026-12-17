from run_v4_profile import *
from statistics import median
rows=read(root/'results/v5-exact/stages.csv')
ref=[x for x in read(root/'results/validation-exact.csv') if x['queue_capacity']=='100' and x['exact_complete']=='1']
known=[x for x in rows if int(x['case'])<=10 and x['stage']=='gate']
assert len(rows)==150 and len(known)==len(ref)==30
for x,y in zip(known,ref):
 assert all(x[k]==y[k] for k in ['case','stage','jobs','ids_cost']) and x['optimum']==y['exact_cost']
lines=[]
for s,j in sorted({(r['stage'],int(r['jobs'])) for r in rows}):
 a=[r for r in rows if r['stage']==s and int(r['jobs'])==j and r['complete']=='1']
 for r in a:
  o=float(r['optimum'])
  assert max(float(r['lower']),float(r['root_bound']))<=o+1e-5 and o<=float(r['upper'])+1e-5
  assert not int(r['certified']) or float(r['upper'])<=1.05*o+1e-5
 def ratio(k,h):return [100*(float(r[k])/float(r[h])-1) for r in a if float(r[h])>0]
 z=dict(stage=s,jobs=j,complete=len(a),total=15)
 if a:
  z.update(ids_optimal=sum(r['ids_cost']==r['optimum'] for r in a),ids_within5=sum(x<=5 for x in ratio('ids_cost','optimum')),cert=sum(int(r['certified']) for r in a),ids_excess=median(ratio('ids_cost','optimum')),opt_over_root=median(ratio('optimum','root_bound')),opt_over_final=median(ratio('optimum','lower')))
 lines.append(z)
print(*lines,sep='\n')
(root/'results/processed/v5-exact.json').write_text(json.dumps(lines,indent=2))
