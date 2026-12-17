from run_v6_fresh import *
from statistics import median,mean
source=(root/'experiments/summarize_end_to_end_quality.py').read_text().split('\nrows=[]\n')[0]
source=source.replace("elif op is not None:raise ValueError(op)","elif op in ('u','h'):m['single']=m.get('single',0)+1\n  elif op is not None:raise ValueError(op)")
ns={'__file__':__file__};exec(source,ns);parse=ns['parse']
plan=json.loads((inp/'plan.json').read_text())
runs=[json.loads(x) for x in (dest/'progress.jsonl').read_text().splitlines()]
assert all(sha(inp/(c+'.qasm'))==v for c,v in plan['inputs'].items())
assert all(sha(bins[k])==v for k,v in plan['bins'].items()) and sha(arch)==plan['arch']
assert all(z['exit']==0 and z['report']['valid'] for z in runs)
by={(z['c'],z['rep'],z['alg']):z for z in runs}
def trace(z):return dest/(z['tag']+'.csv.naviz')
metric='sum_sqrt_batch_max_distance'
data=[]
for c in plan['inputs']:
 for rep in [1,2,3]:
  if any((c,rep,k) not in by for k in bins):continue
  base=by[c,rep,'ids'];h=sha(trace(base))
  for k in ['ids','v5','v6']:
   z=by[c,rep,k];r=z['report'];a=read(dest/(z['tag']+'.csv'))
   assert all(r[m]==base['report'][m] for m in ['cz','layers','qubits'])
   ds=r.get('decisions',[]);accepted=sum(x['take'] for x in ds)
   if k=='v6':
    assert [x['row'] for x in ds]==[i for i,x in enumerate(a) if float(x['upper'])<float(x['ids_cost'])]
    assert all(x['take']==(x['after']+1e-8<x['before']) for x in ds)
    if not accepted:assert sha(trace(z))==h
   m=parse(trace(z));score=m[metric]
   if k=='ids':ref=score
   data.append(dict(c=c,rep=rep,method=k,compiler_s=r['statistics']['totalTime']/1e6,wall_s=z['wall'],rss=z['rss']/1024,forecasts=len(ds),taken=accepted,forecast_s=r.get('forecast_us',0)/1e6,delta=100*(score/ref-1),identical=sha(trace(z))==h,**m))
def report(a):
 out={}
 for k in ['ids','v5','v6']:
  z=[x for x in a if x['method']==k]
  s={m:sum(x[m] for x in z) for m in ['compiler_s','wall_s','forecasts','taken','forecast_s','identical',metric,'atom_moves','move_batches','total_atom_distance']}
  out[k]=s
  s.update(delta=100*(s[metric]/out['ids'][metric]-1),better=sum(x['delta']< -1e-7 for x in z),worse=sum(x['delta']>1e-7 for x in z),peak=max(x['rss'] for x in z),median_delta=median(x['delta'] for x in z))
 return out
print(len(runs),'valid',len(data)//3,'blocks')
summary=report(data)
print(summary)
detail={}
for c in plan['inputs']:
 a=[x for x in data if x['c']==c]
 if not a:continue
 detail[c]=report(a)
 print(c,*[round(detail[c][k]['delta'],3) for k in ['v5','v6']],detail[c]['v6']['taken'],detail[c]['v6']['forecasts'],[round(x['delta'],3) for x in a if x['method']=='v6'])
if len(data)==90:
 (root/'results/processed/v6-fresh.json').write_text(json.dumps(dict(overall=summary,circuits=detail,data=data),indent=2))
