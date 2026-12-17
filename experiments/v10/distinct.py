"""Summarize unique stages across three paired runs and independent evidence export."""
from bench import *
from collections import Counter, defaultdict
data=[json.loads(x) for x in (out/'progress.jsonl').open()]
assert len(data)==80 and all(not z['exit'] and z['report'].get('valid') for z in data)
by={(z['c'],z['rep'],z['m']):z for z in data};assert len(by)==80
plan=json.loads((out/'plan.json').read_text())
def read(c,rep,m):
 with (out/(by[c,rep,m]['tag']+'.csv')).open() as f:return list(csv.DictReader(f))
result=Counter();per={};changes=[]
for x in plan['inputs']:
 c=x['name'];family=x['family'];a=[read(c,r,'v9') for r in (1,2,3)];b=[read(c,r,'v10') for r in (1,2,3)];e=read(c,4,'export')
 assert len({by[c,r,m]['trace'] for r in (1,2,3) for m in ('ids','v9','v10')}|{by[c,4,'export']['trace']})==1
 assert len({len(z) for z in a+b+[e]})==1
 assert len(e)>0
 counts=Counter()
 for j,rows in enumerate(zip(*(a+b+[e])),1):
  for k in ('seq','stage','jobs','ids_cost','case'): assert len({u[k] for u in rows})==1
  st=[u['status'] for u in rows];assert len(set(st)-{'open'})<=1
  s=rows[0];eligible=s['stage']=='storage' and 17<=int(s['jobs'])<=20
  counts['unique']+=1;counts['eligible']+=eligible
  for label,ss in [('v9',st[:3]),('v10',st[3:6])]:
   counts[label+'_all_cert']+=all(k=='certified' for k in ss)
   counts[label+'_any_cert']+='certified' in ss
   counts[label+'_all_refuted']+=all(k=='refuted' for k in ss)
  if st[:3]!=st[3:6]:
   gain=all(k=='open' for k in st[:3]) and all(k=='certified' for k in st[3:6]);loss=all(k=='certified' for k in st[:3]) and all(k=='open' for k in st[3:6])
   counts['consistent_gain']+=gain;counts['consistent_loss']+=loss
   counts['eligible_consistent_gain']+=gain and eligible
   counts['verified_consistent_gain']+=gain and st[6]=='certified'
   counts['any_changed']+=1
   changes.append(dict(c=c,seq=j,stage=s['stage'],jobs=int(s['jobs']),case=s['case'],v9=st[:3],v10=st[3:6],export=st[6],eligible=eligible))
 per[c]=dict(counts);result.update(counts)
summary=dict(total=dict(result),circuits=per,changes=changes)
(out/'distinct.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(dict(total=summary['total'],circuits=summary['circuits']),indent=2))
