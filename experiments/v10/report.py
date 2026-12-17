from bench import *
from collections import Counter,defaultdict
from statistics import median
plan=json.loads((out/'plan.json').read_text());runs=[json.loads(x) for x in (out/'progress.jsonl').open()]
by={(z['c'],z['rep'],z['m']):z for z in runs}
assert len(by)==len(runs)
assert all(z['exit']==0 and z['report'].get('valid') for z in runs),[z['tag'] for z in runs if z['exit'] or not z['report'].get('valid')]
assert sha(exe)==plan['binary'] and sha(arch)==plan['arch'] and all(sha(fresh/(x['name']+'.qasm'))==x['sha256'] for x in plan['inputs'])
pairs=[];times=[];exports=[]
def rows(z):
 p=out/(z['tag']+'.csv')
 assert sha(Path(str(p)+'.naviz'))==z['trace']
 return list(csv.DictReader(p.open()))
for x in plan['inputs']:
 c=x['name']
 for rep in [1,2,3]:
  if not all((c,rep,m) in by for m in ['ids','v9','v10']):continue
  base,a,b=[by[c,rep,m] for m in ['ids','v9','v10']]
  assert len({z['trace'] for z in (base,a,b)})==1 and not rows(base)
  r,s=rows(a),rows(b);assert len(r)==len(s)>0
  for u,v in zip(r,s):
   assert all(u[k]==v[k] for k in ('seq','stage','jobs','ids_cost','case'))
   assert u['status']=='open' or v['status']=='open' or u['status']==v['status']
   pairs.append((c,rep,u,v))
  times.extend([base,a,b])
 if (c,4,'export') in by:
  z=by[c,4,'export'];a=by[c,1,'v10'];assert z['trace']==a['trace']
  r,s=rows(z),rows(a)
  assert len(r)==len(s) and all(all(u[k]==v[k] for k in ['seq','stage','jobs','ids_cost']) for u,v in zip(r,s))
  exports+=r
def eligible(p):return p[2]['stage']=='storage' and 17<=int(p[2]['jobs'])<=20
def stats(a):
 return dict(n=len(a),v9=dict(Counter(u['status'] for _,_,u,v in a)),v10=dict(Counter(v['status'] for _,_,u,v in a)),gain=sum(u['status']!='certified' and v['status']=='certified' for _,_,u,v in a),loss=sum(u['status']=='certified' and v['status']!='certified' for _,_,u,v in a),v9_ms=sum(int(u['us']) for _,_,u,v in a)/1000,v10_ms=sum(int(v['us']) for _,_,u,v in a)/1000)
def report_ts(ts):
 return {m:sum(z['report']['statistics']['totalTime'] for z in ts if z['m']==m)/1e6 for m in ['ids','v9','v10']}
if pairs:
 result=dict(runs=len(runs),overall=stats(pairs),eligible=stats([p for p in pairs if eligible(p)]),ineligible=stats([p for p in pairs if not eligible(p)]),compiler=report_ts(times),circuits={},replicates={},exports=dict(Counter(x['status'] for x in exports)))
 for x in plan['inputs']:
  c=x['name'];p=[p for p in pairs if p[0]==c]
  if p:result['circuits'][c]=dict(overall=stats(p),eligible=stats([q for q in p if eligible(q)]),compiler=report_ts([t for t in times if t['c']==c]))
 for r in (1,2,3):
  p=[p for p in pairs if p[1]==r]
  if p:result['replicates'][r]=dict(overall=stats(p),eligible=stats([q for q in p if eligible(q)]),compiler=report_ts([t for t in times if t['rep']==r]))
 print(json.dumps({k:v for k,v in result.items() if k!='circuits'},indent=2))
 for c,d in result['circuits'].items():print(c,d['eligible'],d['compiler'])
 if len(runs)==80:
  assert len(times)==72 and len(exports)==len(pairs)//3
  (out/'summary.json').write_text(json.dumps(result,indent=2))
