from pathlib import Path
import json,csv,sys
from collections import defaultdict,Counter
if not __debug__:raise RuntimeError('assertions required')
d=Path(__file__).resolve().parent
out=d.parents[1]/'results/v9study'
# Allow additional filter-only checks, forbid larger reference DFS.
s=(d.parent/'v9/check.py').read_text().replace('  assert n<=16','  assert n<=64').replace(' cover(0,empty)',' assert n<=16\n cover(0,empty)')
scope={'__name__':'checker'}
exec(s,scope)
claims=defaultdict(list)
for line in (out/'claims.jsonl').open():
 x=json.loads(line);claims[x['file'],x['seq']].append(x)
obs=defaultdict(set);n=0
for r in csv.DictReader((out/'run.csv').open()):
 n+=1
 if r['status']!='open':obs[r['file'],int(r['seq'])].add(r['status'])
assert n==5507*35
assert set(claims)==set(obs)
cnt=Counter()
for f in sorted(out.glob('*_export.csv.jsonl')):
 for line in f.open():
  z=json.loads(line);key=f.name,z['seq'];lst=claims.pop(key,[])
  if not lst:continue
  assert len(obs[key])==1 and {x['status'] for x in lst}==obs[key]
  for a in lst:
   scope['audit'](dict(z,status=a['status'],witness=a['witness']))
   cnt[a['status']]+=1
 print(f.name,cnt,flush=True)
assert not claims
print('PASS',n,len(obs),cnt)
