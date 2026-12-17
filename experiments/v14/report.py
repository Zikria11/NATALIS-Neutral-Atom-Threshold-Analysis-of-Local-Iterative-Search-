import csv,json
from pathlib import Path
from collections import Counter,defaultdict
root=Path(__file__).resolve().parents[2];out=root/'results/v14'
by=defaultdict(dict)
with (out/'run.csv').open() as f:
 for r in csv.DictReader(f):
  if not r.get('ns') or not r['ns'].isdigit():continue
  k=(Path(r['file']).name,int(r['seq']));k2=(int(r['rep']),int(r['variant']))
  assert k2 not in by[k]
  by[k][k2]=r
complete={k:d for k,d in by.items() if len(d)==12}
summary=defaultdict(Counter);groups=defaultdict(Counter);changes=[]
for k,d in complete.items():
 assert len({r['jobs'] for r in d.values()})==1 and len({r['stage'] for r in d.values()})==1
 assert len({r['status'] for r in d.values()}-{'open'})<=1
 n=int(d[1,0]['jobs']);stage=d[1,0]['stage'];base=[d[r,0]['status'] for r in range(1,4)]
 fam='synthetic' if k[0].startswith('new-') else k[0].split('-')[0]
 for m in range(4):
  st=[d[r,m]['status'] for r in range(1,4)]
  base=[d[r,1 if m==3 else 0]['status'] for r in range(1,4)]
  c=Counter(unique=1,all_cert=int(st==['certified']*3),all_refuted=int(st==['refuted']*3),all_open=int(st==['open']*3),
            all_decisive=int('open' not in st),gain_cert=int(base==['open']*3 and st==['certified']*3),gain_refuted=int(base==['open']*3 and st==['refuted']*3),
            loss_cert=int(base==['certified']*3 and st==['open']*3),loss_refuted=int(base==['refuted']*3 and st==['open']*3))
  for r in range(1,4):
   z=d[r,m];c[z['status']]+=1;c['ns']+=int(z['ns']);c['timeout']+=z['reason']=='timeout'
  summary[m].update(c)
  for label in ('family:'+fam,'stage:'+stage,'jobs:' + ('1-4' if n<=4 else '5-8' if n<=8 else '9-16' if n<=16 else '17+')):
   groups[(label,m)].update(c)
  if m and st!=base:
   changes.append(dict(file=k[0],seq=k[1],variant=m,stage=stage,jobs=n,base=base,statuses=st))
result=dict(stages=len(complete),total={str(k):dict(v) for k,v in summary.items()},groups={f'{k[0]}:{k[1]}':dict(v) for k,v in groups.items()},changes=changes)
print(json.dumps(dict(stages=result['stages'],total=result['total']),indent=2))
if len(complete)==5507:
 assert len(by)==5507
 (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
