import csv,json,sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v14'))
from check import cost
r=Path('results/sota-standard');cases={z['seq']:z for z in map(json.loads,open('results/v14/tiny.jsonl'))}
seen=set();cnt=Counter()
for x in csv.DictReader((r/'tiny.csv').open()):
 i=int(x['seq']);k=(i,x['method'],int(x['rep']));assert k not in seen;seen.add(k)
 assert x['status'] in ('open',cases[i]['expected']),(x,cases[i]['expected'])
 cnt[x['method'],x['status']]+=1
assert len(seen)==len(cases)*25
w=0
for c in map(json.loads,(r/'tiny.claims.jsonl').open()):
 z=cases[c['seq']];assert c['status']==z['expected']
 if c['status']=='refuted':
  v=cost(z['table'],c['witness']);assert z['opt']<=v and 21*v<20*z['cost'];w+=1
print('PASS',len(seen),'exact small decisions',w,'witnesses',dict(cnt))
