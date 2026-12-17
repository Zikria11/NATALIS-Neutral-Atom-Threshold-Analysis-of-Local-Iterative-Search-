import csv,json
from pathlib import Path
from collections import Counter,defaultdict
root=Path(__file__).resolve().parents[2];out=root/'results/v11'
by=defaultdict(dict);times=defaultdict(float);reasons=Counter()
with (out/'run.csv').open() as f:
 for r in csv.DictReader(f):
  if not r.get('ns') or not r['ns'].isdigit():continue
  k=(Path(r['file']).name,int(r['seq']));k2=(int(r['rep']),int(r['variant']))
  assert k2 not in by[k]
  by[k][k2]=r
n=len(by);complete={k:d for k,d in by.items() if len(d)==9}
def family(f):
 return 'fresh-synthetic' if f.startswith('new-') else f.split('-')[0]
stats=defaultdict(Counter);changes=[];per=defaultdict(Counter)
for k,d in complete.items():
 assert {int(r['jobs']) for r in d.values()}=={int(d[1,0]['jobs'])}
 assert {r['stage'] for r in d.values()}=={d[1,0]['stage']}
 assert len({r['status'] for r in d.values()}-{'open'})<=1
 for m in range(3):
  status=[d[r,m]['status'] for r in range(1,4)]
  base=[d[r,0]['status'] for r in range(1,4)]
  c=Counter({'unique':1,'all_cert':int(status==['certified']*3),'all_refuted':int(status==['refuted']*3),'all_open':int(status==['open']*3),'gain':int(base==['open']*3 and status==['certified']*3),'loss':int(base==['certified']*3 and status==['open']*3),'new_refuted':int(base==['open']*3 and status==['refuted']*3)})
  for r in range(1,4):
   z=d[r,m];c[z['status']]+=1;c['ns']+=int(z['ns']);c['timeout']+=z['reason']=='timeout';c['hall']+=z['reason']=='hall'
  stats[m].update(c);per[(family(k[0]),m)].update(c)
  if m and (c['gain'] or c['loss'] or c['new_refuted']):changes.append(dict(file=k[0],seq=k[1],variant=m,stage=d[1,0]['stage'],jobs=int(d[1,0]['jobs']),statuses=status,base=base))
summary=dict(stages=len(complete),total={str(k):dict(v) for k,v in stats.items()},families={f'{k[0]}:{k[1]}':dict(v) for k,v in per.items()},changes=changes)
print(json.dumps(dict(stages=summary['stages'],total=summary['total']),indent=2))
if len(complete)==5507:
 assert n==5507
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
