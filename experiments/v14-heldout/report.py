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
methods=['v9','v12','v14'];all_methods=['ids',*methods]
def rows(z):
 p=out/(z['tag']+'.csv');assert sha(Path(str(p)+'.naviz'))==z['trace'];return list(csv.DictReader(p.open()))
def ident(z):return tuple(z[k] for k in ('seq','stage','case','jobs','ids_cost'))
for x in plan['inputs']:
 c=x['name'];records=[];e=None;hashes=set()
 for r in (1,2,3):
  if not all((c,r,m) in by for m in all_methods):continue
  group=[by[c,r,m] for m in all_methods]
  hashes.update(z['trace'] for z in group);assert len(hashes)==1
  base,*rr=map(rows,group);assert not base and len({len(p) for p in rr})==1 and rr[0]
  for row in zip(*rr):
   assert len({ident(q) for q in row})==1 and len({q['status'] for q in row}-{'open'})<=1
   z=row[0]
   for key in ('all',c,'stage:'+z['stage'],'jobs:'+('1-4' if int(z['jobs'])<=4 else '5-8' if int(z['jobs'])<=8 else '9-16' if int(z['jobs'])<=16 else '17+'),'rep:'+str(r)):
    k=counts[key];k['n']+=1
    for m,q in zip(methods,row):
     k[m+'_'+q['status']]+=1;k[m+'_us']+=int(q['us'])
  for key in ('all',c,'rep:'+str(r)):
   for z in group:times[key][z['m']]+=z['report']['statistics']['totalTime']/1e6
  records.append(rr)
 if (c,4,'export') in by:
  z=by[c,4,'export'];hashes.add(z['trace']);assert len(hashes)==1
  e=rows(z)
  for v in e:exports[v['status']]+=1
 if len(records)==3:
  ls=[r[i] for r in records for i in range(3)]
  if e is not None:ls.append(e)
  assert len({len(q) for q in ls})==1
  for i,rr in enumerate(zip(*ls),1):
   assert len({ident(q) for q in rr})==1 and len({q['status'] for q in rr}-{'open'})<=1
   st={m:[rr[j*3+k]['status'] for j in range(3)] for k,m in enumerate(methods)}
   stage=rr[0]['stage'];export=rr[9]['status'] if e else None
   for key in ('all',c,'stage:'+stage):
    k=distinct[key];k['n']+=1
    for m,s in st.items():
     k[m+'_all_decisive']+='open' not in s
     for q in ('certified','refuted'):k[m+'_all_'+q]+=s==[q]*3
    for m in ('v9','v12'):
     a,b=st[m],st['v14']
     for q in ('certified','refuted'):
      gain=a==['open']*3 and b==[q]*3;loss=a==[q]*3 and b==['open']*3
      k[m+'_gain_'+q]+=gain;k[m+'_loss_'+q]+=loss
      k[m+'_export_replay_gain_'+q]+=gain and export==q
   if len({tuple(s) for s in st.values()})>1:changes.append(dict(c=c,seq=i,stage=stage,jobs=int(rr[0]['jobs']),**st,export=export))
s=dict(runs=len(runs),counts={k:dict(v) for k,v in counts.items()},compiler={k:dict(v) for k,v in times.items()},distinct={k:dict(v) for k,v in distinct.items()},exports=dict(exports),changes=changes)
print(json.dumps(dict(runs=s['runs'],counts=s['counts'].get('all',{}),compiler=s['compiler'].get('all',{}),distinct=s['distinct'].get('all',{}),exports=s['exports']),indent=2))
if len(runs)==78:
 assert all((x['name'],4,'export') in by for x in plan['inputs'])
 assert sum(exports.values())==distinct['all']['n']
 (out/'summary.json').write_text(json.dumps(s,indent=2)+'\n')
