import csv,json
from collections import Counter,defaultdict
from bench import root,out,fresh,arch,exe,sha
from pathlib import Path
plan=json.loads((out/'plan.json').read_text());runs=[json.loads(x) for x in (out/'progress.jsonl').open()]
by={(z['c'],z['rep'],z['m']):z for z in runs}
assert len(by)==len(runs)
assert all(z['exit']==0 and z['report'].get('valid') for z in runs),[(z['tag'],z['exit']) for z in runs if z['exit'] or not z['report'].get('valid')]
assert sha(exe)==plan['binary'] and sha(arch)==plan['arch'] and all(sha(fresh/(x['name']+'.qasm'))==x['sha256'] for x in plan['inputs'])
counts=defaultdict(Counter);times=defaultdict(Counter);distinct=defaultdict(Counter);changes=[];exports=Counter()
def rows(z):
 p=out/(z['tag']+'.csv');assert sha(Path(str(p)+'.naviz'))==z['trace'];return list(csv.DictReader(p.open()))
def ident(z):return tuple(z[k] for k in ('seq','stage','case','jobs','ids_cost'))
for x in plan['inputs']:
 c=x['name'];records=[];e=None;hashes=set()
 for r in (1,2,3):
  if not all((c,r,m) in by for m in ('ids','v9','v12')):continue
  group=[by[c,r,m] for m in ('ids','v9','v12')]
  hashes.update(z['trace'] for z in group);assert len(hashes)==1
  base,a,b=map(rows,group);assert not base and len(a)==len(b)>0
  for j,(u,v) in enumerate(zip(a,b)):
   assert ident(u)==ident(v) and len({u['status'],v['status']}-{'open'})<=1
   for key in ('all',c,'stage:'+u['stage'],'jobs:'+('1-4' if int(u['jobs'])<=4 else '5-8' if int(u['jobs'])<=8 else '9-16' if int(u['jobs'])<=16 else '17+'),'rep:'+str(r)):
    k=counts[key];k['n']+=1
    for m,z in (('v9',u),('v12',v)):
     k[m+'_'+z['status']]+=1;k[m+'_us']+=int(z['us'])
  for key in ('all',c,'rep:'+str(r)):
   for z in group:times[key][z['m']]+=z['report']['statistics']['totalTime']/1e6
  records.append((a,b))
 if (c,4,'export') in by:
  z=by[c,4,'export'];hashes.add(z['trace']);assert len(hashes)==1
  e=rows(z)
  for v in e:exports[v['status']]+=1
 if len(records)==3:
  ls=[r[i] for r in records for i in (0,1)]
  if e is not None:ls.append(e)
  assert len({len(q) for q in ls})==1
  for i,rr in enumerate(zip(*ls),1):
   assert len({ident(q) for q in rr})==1 and len({q['status'] for q in rr}-{'open'})<=1
   a=[rr[k]['status'] for k in (0,2,4)];b=[rr[k]['status'] for k in (1,3,5)];stage=rr[0]['stage'];export=rr[6]['status'] if e else None
   gain='none';loss='none'
   for q in ('certified','refuted'):
    if a==['open']*3 and b==[q]*3:gain=q
    if a==[q]*3 and b==['open']*3:loss=q
   for key in ('all',c,'stage:'+stage):
    k=distinct[key];k['n']+=1;k['v9_all_decisive']+='open' not in a;k['v12_all_decisive']+='open' not in b
    for q in ('certified','refuted'):
     k['v9_all_'+q]+=a==[q]*3;k['v12_all_'+q]+=b==[q]*3;k['gain_'+q]+=gain==q;k['loss_'+q]+=loss==q
     k['export_verified_gain_'+q]+=gain==q and export==q
   if a!=b:changes.append(dict(c=c,seq=i,stage=stage,jobs=int(rr[0]['jobs']),v9=a,v12=b,export=export,gain=gain,loss=loss))
s=dict(runs=len(runs),counts={k:dict(v) for k,v in counts.items()},compiler={k:dict(v) for k,v in times.items()},distinct={k:dict(v) for k,v in distinct.items()},exports=dict(exports),changes=changes)
print(json.dumps(dict(runs=s['runs'],counts=s['counts'].get('all',{}),compiler=s['compiler'].get('all',{}),distinct=s['distinct'].get('all',{}),exports=s['exports']),indent=2))
if len(runs)==60:
 assert len(distinct)==9 # all, six inputs, two stage types
 assert all((x['name'],4,'export') in by for x in plan['inputs'])
 assert sum(exports.values())==distinct['all']['n']
 (out/'summary.json').write_text(json.dumps(s,indent=2)+'\n')
