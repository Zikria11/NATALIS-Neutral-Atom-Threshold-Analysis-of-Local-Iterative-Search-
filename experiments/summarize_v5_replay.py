from run_v5_fixed import *
import re
coord=re.compile(r'\((-?[\d.]+),\s*(-?[\d.]+)\)\s+(atom\w+)')
def metrics(p):
 blocks=p.read_text().split('@+ ')
 pos={a:(float(x),float(y)) for x,y,a in coord.findall(blocks[0])}
 scores=[0.];moves=0;batches=0;distance=0
 for block in blocks[1:]:
  op=block.split()[0]
  if op=='cz':scores.append(0.)
  elif op=='move':
   ds=[]
   for x,y,a in coord.findall(block):
    dst=float(x),float(y);ds.append(math.dist(pos[a],dst));pos[a]=dst
   scores[-1]+=math.sqrt(max(ds));moves+=len(ds);batches+=1;distance+=sum(ds)
  else:assert op in ('load','store','u')
 assert len(scores)==14
 return dict(score=sum(scores),moves=moves,batches=batches,distance=distance,segments=scores)
baseline=work/'44136fa355b3.csv.naviz'
orig=metrics(baseline)
outdata=dict(baseline=orig,runs={},isolated={})
print('base',orig)
for rep in [1,2,3]:
 keys=json.loads((base/f'r{rep}.json').read_text())
 assert sha(trace(keys[-1]))==sha(ref(rep))
 assert sha(baseline)==sha(dest/f'graph-24-{rep}-ids-diagnostic.csv.naviz')
 prev=orig;rr=[]
 for key,(i,s) in zip(keys,specs(rep,'apply'),strict=True):
  z=metrics(trace(key));dif=[round(a-b,4) for a,b in zip(z['segments'],prev['segments'])]
  inc=100*(z['score']-prev['score'])/orig['score'];total=100*(z['score']/orig['score']-1)
  print(rep,i,round(100*(s['cost']/s['ids']-1),2),round(inc,3),round(total,3),z['moves'],z['batches'],dif)
  rr.append(dict(key=key,row=i,local=s,metrics=z,delta=dif,increment_pp=inc,total_pct=total));prev=z
 outdata['runs'][rep]=rr
for key in json.loads((work/'plan.json').read_text())['single']:
 if key:
  z=metrics(work/(key+'.csv.naviz'));cfg=json.loads((work/(key+'.target')).read_text())
  print(cfg,round(100*(z['score']/orig['score']-1),2));outdata['isolated'][key]=dict(target=cfg,metrics=z)
(root/'results/processed/v5-replay.json').write_text(json.dumps(outdata,indent=2))
