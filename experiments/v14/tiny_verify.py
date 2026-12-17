import csv,json
from pathlib import Path
from collections import Counter
from check import cost
root=Path(__file__).resolve().parents[2];out=root/'results/v14'
cases={z['seq']:z for z in map(json.loads,(out/'tiny.jsonl').open())};obs=Counter();seen=set();n=0
for r in csv.DictReader((out/'tiny-run/run.csv').open()):
 i=int(r['seq']);m=int(r['variant']);rep=int(r['rep']);key=(i,m,rep);assert key not in seen;seen.add(key)
 assert r['status'] in ('open',cases[i]['expected']),(r,cases[i]['expected'])
 obs[m,r['status']]+=1;n+=1
assert n==len(cases)*12
w=0
for r in map(json.loads,(out/'tiny-run/claims.jsonl').open()):
 z=cases[r['seq']];assert r['status']==z['expected']
 if r['status']=='refuted':
  v=cost(z['table'],r['witness']);assert z['opt']<=v and 21*v<20*z['cost'];w+=1
print('PASS',len(cases),n,{str(k):v for k,v in obs.items()},'independently replayed witnesses',w)
