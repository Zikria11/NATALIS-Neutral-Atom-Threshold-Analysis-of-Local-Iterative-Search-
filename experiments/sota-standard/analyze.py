from pathlib import Path
import csv,json,sys
from collections import Counter,defaultdict
p=Path(sys.argv[1]);reps=int(sys.argv[2]);expect=int(sys.argv[3]);methods=25
groups=defaultdict(Counter);by=defaultdict(dict);seen=set();n=0
def bucket(j):return '1-4' if j<=4 else '5-8' if j<=8 else '9-16' if j<=16 else '17+'
for r in csv.DictReader(p.open()):
 f=Path(r['file']).name;i=int(r['seq']);m=r['method'];rep=int(r['rep']);k=(f,i,m,rep)
 assert k not in seen;seen.add(k);assert r['status'] in ('certified','refuted','open')
 by[f,i][m,rep]=r['status']
 for key in ('all',f,'stage:'+r['stage'],'jobs:'+bucket(int(r['jobs']))):
  c=groups[key,m];c['n']+=1;c[r['status']]+=1;c['ns']+=int(r['ns']);c['reason:'+r['reason']]+=1;c['nodes']+=int(r['nodes']);c['peak']=max(c['peak'],int(r['peak']))
 n+=1
assert n==expect*methods*reps,(n,expect*methods*reps)
mnames=sorted({x[1] for x in groups});assert len(mnames)==methods
stable=defaultdict(Counter);disagreements=[]
for (f,i),s in by.items():
 assert len(s)==methods*reps
 if len(set(s.values())-{'open'})>1:disagreements.append((f,i,s))
 for m in mnames:
  st=[s[m,r] for r in range(1,reps+1)]
  for g in ('all',f):
   c=stable[g,m];c['n']+=1
   for a in ('certified','refuted'):
    c['all_'+a]+=st==[a]*reps;c['any_'+a]+=a in st
   c['all_decisive']+='open' not in st
   c['ever_decisive']=c.get('ever_decisive',0)+any(x!='open' for x in st)
assert not disagreements,disagreements[:1]
o={'observations':n,'distinct':len(by),'methods':mnames,'groups':{g:{m:dict(groups[g,m]) for m in mnames if (g,m) in groups} for g in sorted({g for g,m in groups})},'stable':{g:{m:dict(stable[g,m]) for m in mnames} for g in sorted({g for g,m in stable})}}
p.with_suffix('.summary.json').write_text(json.dumps(o,indent=2)+'\n')
print('COMPLETE',n,len(by))
print('method cert refuted open stable_decisive solver_s peak_reported states')
for m in sorted(mnames,key=lambda m:(-stable['all',m]['all_decisive'],groups['all',m]['ns'])):
 c=groups['all',m];print(m,c['certified'],c['refuted'],c['open'],stable['all',m]['all_decisive'],round(c['ns']/1e9,3),c['peak'])
