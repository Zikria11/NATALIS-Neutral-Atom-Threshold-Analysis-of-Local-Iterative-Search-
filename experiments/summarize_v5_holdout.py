from run_v5_holdout import *
from statistics import mean,median
source=(root/'experiments/summarize_end_to_end_quality.py').read_text().split('\nrows=[]\n')[0]
source=source.replace("elif op is not None:raise ValueError(op)","elif op in ('u','h'):m['single']=m.get('single',0)+1\n  elif op is not None:raise ValueError(op)")
ns={'__file__':__file__};exec(source,ns);parse=ns['parse']
plan=json.loads((inp/'plan.json').read_text())
runs=[json.loads(x) for x in (dest/'progress.jsonl').read_text().splitlines()]
assert all(sha(inp/(c+'.qasm'))==v for c,v in plan['inputs'].items())
assert all(sha(bins[k])==v for k,v in plan['bins'].items()) and sha(arch)==plan['arch']
assert all(z['exit']==0 and z['report']['valid'] for z in runs)
by={(z['c'],z['rep'],z['alg'],z['kind']):z for z in runs}
def trace(z):return dest/(z['tag']+'.csv.naviz')
def rows(z):return read(dest/(z['tag']+'.csv'))
def gap(x):return 100*(float(x['upper'])/float(x['lower'])-1) if float(x['lower']) else (0 if not float(x['upper']) else math.inf)
def cert(x):return int(x['certified'])
def pct(a,b):return 100*(a/b-1)
allrows=[];timings=[];circuits=[]
for c in plan['inputs']:
 seen=[]
 for rep in [1,2,3]:
  if any((c,rep,k,h) not in by for k in bins for h in ['diagnostic','apply'] if k!='ids' or h=='diagnostic'):continue
  base=by[c,rep,'ids','diagnostic']
  assert not rows(base)
  diags=[by[c,rep,k,'diagnostic'] for k in ('v4','v5')]
  assert all(sha(trace(z))==sha(trace(base)) for z in diags)
  a,b=map(rows,diags)
  key=lambda r:tuple(r[k] for k in ('case','stage','jobs','ids_cost'))
  assert list(map(key,a))==list(map(key,b)) and len(a)>0
  if seen:assert seen==list(map(key,a))
  seen=list(map(key,a))
  allrows.extend((c,rep,i,x,y) for i,(x,y) in enumerate(zip(a,b)))
  for z in [base,by[c,rep,'v4','apply'],by[c,rep,'v5','apply']]:
   timings.append(dict(c=c,rep=rep,alg=z['alg'],compiler_s=z['report']['statistics']['totalTime']/1e6,rss_mib=z['rss']/1024,wall_s=z['wall'],**parse(trace(z))))
 if seen:circuits.append(c)
print(len(runs),'valid runs',len(timings)//3,'complete blocks')
def summarize(pairs):
 res={}
 for i,k in [(3,'v4'),(4,'v5')]:
  a=[p[i] for p in pairs];pos=[r for r in a if float(r['ids_cost'])>0]
  res[k]=dict(n=len(a),cert=sum(map(cert,a)),positive=len(pos),cert_positive=sum(map(cert,pos)),median_gap=median(map(gap,a)),p90_gap=sorted(map(gap,a))[math.ceil(.9*len(a))-1],evaluated=sum(int(x['evaluated']) for x in a),over110=sum(int(x['microseconds'])>55000 for x in a),mean_local_reduction=mean(-pct(float(r['upper']),float(r['ids_cost'])) for r in pos))
 res['gains']=sum(cert(y)>cert(x) for c,r,i,x,y in pairs)
 res['losses']=sum(cert(y)<cert(x) for c,r,i,x,y in pairs)
 return res
def totals(t):
 return {k:{m:sum(z[m] for z in t if z['alg']==k) for m in ['compiler_s','wall_s','atom_moves','move_batches','sum_sqrt_batch_max_distance','total_atom_distance','atom_transfers']}|dict(peak_mib=max(z['rss_mib'] for z in t if z['alg']==k)) for k in bins}
if allrows:
 report=dict(diagnostic=summarize(allrows),applied=totals(timings),circuits={},runs=timings)
 print(report['diagnostic']);print(report['applied'])
 for c in circuits:
  d=summarize([p for p in allrows if p[0]==c]);t=totals([z for z in timings if z['c']==c])
  report['circuits'][c]=dict(diagnostic=d,applied=t)
  print(c,d['v4']['n'],d['v4']['cert'],d['v5']['cert'],*[round(pct(t[k]['sum_sqrt_batch_max_distance'],t['ids']['sum_sqrt_batch_max_distance']),3) for k in ('v4','v5')])
 if len(runs)==90:
  assert len(timings)==54
  report['replicates']=[summarize([p for p in allrows if p[1]==r]) for r in (1,2,3)]
  print('replicate counts',[(d['v4']['cert'],d['v5']['cert']) for d in report['replicates']])
  (root/'results/processed/v5-holdout.json').write_text(json.dumps(report,indent=2,allow_nan=False))
