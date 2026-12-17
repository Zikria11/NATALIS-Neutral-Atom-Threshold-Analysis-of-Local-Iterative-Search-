from bench import *
from collections import Counter
from statistics import median
def report(name):
 plan=json.loads((out/(name+'-plan.json')).read_text())
 runs=[json.loads(x) for x in (out/(name+'.jsonl')).open()]
 assert sha(exe)==plan['binary'] and plan['architecture']==sha(suite/'architecture.json')
 assert all(sha(source(c))==v for c,v in plan['inputs'].items())
 assert sorted([z[k] for k in ('c','rep','m','cpu')] for z in runs)==sorted(plan['tasks'])
 by={(z['c'],z['rep'],z['m']):z for z in runs}
 assert len(by)==len(runs)
 data={}
 for key,z in by.items():
  p=out/(z['tag']+'.csv')
  assert z['exit']==0 and z['report']['valid'] and sha(Path(str(p)+'.naviz'))==z['trace']==by[key[0],key[1],'ids']['trace']
  data[key]=list(csv.DictReader(p.open()))
 for c,i,m in by:
  if m!='v9':continue
  a=data[c,i,'plain'];b=data[c,i,m];assert len(a)==len(b)>0 and not data[c,i,'ids']
  for x,y in zip(a,b):
   assert all(x[k]==y[k] for k in ('seq','case','stage','jobs','ids_cost','root','pair'))
   assert x['status']=='open' or y['status']=='open' or x['status']==y['status']
 def stats(keys):
  a=[x for k in keys for x in data[k]]
  z=Counter(x['status'] for x in a)
  return dict(n=len(a),cert=z['certified'],refuted=z['refuted'],unresolved=z['open'],by_reason=dict(Counter(x['reason'] for x in a)),us=sum(int(x['us']) for x in a),compiler=sum(by[k]['report']['statistics']['totalTime'] for k in keys)/1e6,wall=sum(by[k]['wall'] for k in keys),large=sum(int(x['jobs'])>4 for x in a),large_cert=sum(int(x['jobs'])>4 and x['status']=='certified' for x in a),pair_improved=sum(float(x['pair'])>float(x['root']) for x in a))
 def group(keys):return {m:stats([k for k in keys if k[2]==m]) for m in ('ids','plain','v9')}
 cts={c:group([k for k in by if k[0]==c]) for c in plan['inputs']}
 reps={i:group([k for k in by if k[1]==i]) for i in sorted(set(k[1] for k in by))}
 rows=group(by)
 print(name,rows)
 for c,x in cts.items():
  a=x['v9'];print(c,a['n'],x['plain']['cert'],a['cert'],a['refuted'],a['unresolved'],round(100*(a['compiler']/x['ids']['compiler']-1),2))
 for i,r in reps.items():print(i,round(100*(r['v9']['compiler']/r['ids']['compiler']-1),3))
 result=dict(suite=name,runs=len(runs),summary=rows,circuits=cts,repetitions=reps)
 (out/(name+'-summary.json')).write_text(json.dumps(result,indent=2))
 return result
if __name__=='__main__':
 for name in sys.argv[1:]:report(name)
