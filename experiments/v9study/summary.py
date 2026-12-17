from pathlib import Path
import csv,statistics,json
from collections import defaultdict,Counter
d=Path(__file__).resolve().parents[2];out=d/'results/v9study'
names=['Root','Pair root','Plain DFS','Pair + DFS','Single + filter + DFS','V9','Filter to 64']
data=defaultdict(dict)
for r in csv.DictReader((out/'run.csv').open()):
 key=(r['file'].split('_1_export')[0],int(r['seq']),r['stage'],int(r['jobs']))
 k=int(r['variant']),int(r['rep'])
 assert k not in data[key]
 data[key][k]=(r['status'],int(r['ns']),r['reason'])
assert len(data)==5507 and all(len(x)==35 for x in data.values())
def stats(keys,m):
 v=[data[k] for k in keys]
 ns=[sum(x[m,i][1] for x in v)/1e6 for i in range(1,6)]
 yes=[sum(x[m,i][0]=='certified' for x in v) for i in range(1,6)]
 no=[sum(x[m,i][0]=='refuted' for x in v) for i in range(1,6)]
 return dict(stages=len(v),cert=statistics.median(yes),range=[min(yes),max(yes)],refuted=statistics.median(no),ms=round(statistics.median(ns),3),counts=yes)
def family(k):
 c=k[0]
 if c.startswith('new-match'):return 'Matching'
 if c.startswith('new-'):return 'Random graph'
 return c.rsplit('-',1)[0]
groups={}
for label,pred in [('Synthetic',lambda k:k[0].startswith('new-')),('Standard',lambda k:not k[0].startswith('new-'))]:
 for lo,hi in [(0,9999),(4,9999),(4,16),(16,64),(64,9999)]:
  keys=[k for k in data if pred(k) and lo<k[3]<=hi]
  if not keys:continue
  groups[f'{label} {lo+1}-{hi}']=[stats(keys,m) for m in range(7)]
for f in sorted({family(k) for k in data}):
 keys=[k for k in data if family(k)==f and k[3]>4]
 if keys:groups[f]=[stats(keys,m) for m in range(7)]
for key,vs in groups.items():print(key,vs[0]['stages'],[v['cert'] for v in vs],[v['ms'] for v in vs])
(out/'summary.json').write_text(json.dumps(dict(variants=names,groups=groups),indent=2))
