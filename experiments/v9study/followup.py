from pathlib import Path
import csv,statistics,collections,json
root=Path(__file__).resolve().parents[2];d=root/'results/v9study'
assert 'PASS 192745' in (root/'logs/v9study-verify.log').read_text()
a=collections.defaultdict(dict)
with (d/'run.csv').open() as f:
 for r in csv.DictReader(f):
  if r['variant'] in ['5','6'] and 17<=int(r['jobs'])<=64:
   a[r['file'],r['seq'],int(r['jobs']),r['stage']][int(r['rep']),int(r['variant'])]=r['status'],int(r['ns'])
assert len(a)==2345
gains=collections.Counter()
for (f,i,n,s),v in a.items():
 g=sum(v[j,5][0]=='open' and v[j,6][0]=='certified' for j in range(1,6))
 if g:gains[f.split('_1_export')[0],n,s,g]+=1
 assert all(v[j,5][0]!='certified' or v[j,6][0]=='certified' for j in range(1,6))
print(gains)
for name,func in [('V9',lambda n,s:5),('all64',lambda n,s:6),('storage20',lambda n,s:6 if s=='storage' and n<=20 else 5)]:
 z=[[v[j,func(n,s)] for (f,i,n,s),v in a.items()] for j in range(1,6)]
 print(name,[sum(x=='certified' for x,_ in r) for r in z],statistics.median(sum(t for _,t in r) for r in z)/1e6)
