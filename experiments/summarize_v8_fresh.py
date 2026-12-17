from run_v8_fresh import *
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
  for k in ['ids','v7','fixed','v8']:
   z=by[c,rep,k];r=z['report'];a=read(dest/(z['tag']+'.csv'))
   assert all(r[m]==base['report'][m] for m in ['cz','layers','qubits'])
   ds=r.get('decisions',[]);accepted=sum(x['take'] for x in ds)
   if k!='ids':
    assert [x['row'] for x in ds]==[i for i,x in enumerate(a) if float(x['upper'])<float(x['ids_cost'])]
    assert all(x['take']==(x['after']+1e-8<x['before']) for x in ds)
    if not accepted:assert sha(trace(z))==h
   skips=[i for i,x in enumerate(a) if int(x['jobs'])>(6 if x['stage']=='gate' else 12)]
   if k!='ids':
    for i,x in enumerate(a):
     assert int(x['active'])==int(i not in skips)
     if i in skips:
      assert int(x['expansions'])==0 and x['upper']==x['ids_cost']
      assert float(x['lower'])==min(float(x['upper']),float(x['root_bound']))
   stats=dict(stages=len(a),large=len(skips),search=sum(int(x['microseconds']) for x in a)/1e6,cert=sum(int(x['certified']) for x in a),largecert=sum(int(a[i]['certified']) for i in skips),largeroot=sum(21*float(a[i]['root_bound'])>=20*float(a[i]['ids_cost']) for i in skips),largetakes=sum(x['take'] and x['row'] in skips for x in ds),over110=sum(int(x['microseconds'])>1100*int(x['budget']) for x in a))
   reject={x['row'] for x in ds if not x['take']}
   def retained(i,x):
    if i not in reject:return int(x['certified'])
    if 'ids_cert' in x:return int(x['ids_cert'])
    return int(20*float(x['ids_cost'])<=21*float(x['lower']))
   if k in ['v8','fixed']:
    for x in a:
     assert int(x['allowance_ms']) in ([3,10,25] if k=='v8' else [6])
     assert (int(x['first_gain_us'])>=0)==(int(x['improvements'])>0)
   stats.update(retained=sum(retained(i,x) for i,x in enumerate(a)),early=sum(0<=int(x.get('first_gain_us',-1))<=3000 for x in a),mid=sum(x.get('allowance_ms')=='10' for x in a),long=sum(x.get('allowance_ms')=='25' for x in a))
   m=parse(trace(z));score=m[metric]
   if k=='ids':ref=score
   data.append(dict(c=c,rep=rep,method=k,compiler_s=r['statistics']['totalTime']/1e6,wall_s=z['wall'],rss=z['rss']/1024,forecasts=len(ds),taken=accepted,forecast_s=r.get('forecast_us',0)/1e6,delta=100*(score/ref-1),identical=sha(trace(z))==h,**stats,**m))
def report(a):
 out={}
 for k in ['ids','v7','fixed','v8']:
  z=[x for x in a if x['method']==k]
  s={m:sum(x[m] for x in z) for m in ['retained','early','mid','long','stages','large','search','cert','largecert','largeroot','largetakes','over110','compiler_s','wall_s','forecasts','taken','forecast_s','identical',metric,'atom_moves','move_batches','total_atom_distance']}
  out[k]=s
  s.update(delta=100*(s[metric]/out['ids'][metric]-1),better=sum(x['delta']< -1e-7 for x in z),worse=sum(x['delta']>1e-7 for x in z),peak=max(x['rss'] for x in z),median_delta=median(x['delta'] for x in z))
 return out
print(len(runs),'valid',len(data)//4,'blocks')
summary=report(data)
print(summary)
detail={}
for c in plan['inputs']:
 a=[x for x in data if x['c']==c]
 if not a:continue
 detail[c]=report(a)
 print(c,*[round(detail[c][k]['delta'],3) for k in ['v7','fixed','v8']],detail[c]['v8']['taken'],detail[c]['v8']['forecasts'],[round(x['delta'],3) for x in a if x['method']=='v8'])
if len(data)==120:
 (root/'results/processed/v8-fresh.json').write_text(json.dumps(dict(overall=summary,circuits=detail,data=data),indent=2))
