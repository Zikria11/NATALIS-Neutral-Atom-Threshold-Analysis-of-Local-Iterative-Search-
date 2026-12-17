from pathlib import Path
import re,json,math,statistics as st
root=Path(__file__).resolve().parents[1];p=root/'results/end-to-end'
coord=re.compile(r'\((-?[\d.]+),\s*(-?[\d.]+)\)\s+(atom\w+)')
def parse(path):
 pos={};op=None;data=[];m={'move_batches':0,'atom_moves':0,'total_atom_distance':0.,'sum_batch_max_distance':0.,'sum_sqrt_batch_max_distance':0.,'load_batches':0,'store_batches':0,'atom_transfers':0,'cz_batches':0}
 def flush():
  if op=='move':
   ds=[]
   for x,y,a in coord.findall(' '.join(data)):
    dst=(float(x),float(y));ds.append(math.dist(pos[a],dst));pos[a]=dst
   assert ds
   m['move_batches']+=1;m['atom_moves']+=len(ds);m['total_atom_distance']+=sum(ds);m['sum_batch_max_distance']+=max(ds);m['sum_sqrt_batch_max_distance']+=math.sqrt(max(ds))
  elif op in ('load','store'):
   m[op+'_batches']+=1;m['atom_transfers']+=len(re.findall(r'\batom\w+\b',' '.join(data)))
  elif op=='cz':m['cz_batches']+=1
  elif op is not None:raise ValueError(op)
 for line in path.read_text().splitlines():
  if line.startswith('atom '):
   x,y,a=coord.search(line).groups();pos[a]=(float(x),float(y))
  elif line.startswith('@+ '):
   flush();v=line.split(maxsplit=2);op=v[1];data=[v[2]] if len(v)>2 else []
  elif op is not None:data.append(line)
 flush()
 # Native trace geometry metrics only; no hardware-calibrated execution/fidelity model.
 return m
rows=[]
for arch in ('original','wide'):
 for mode in ('ids','erasure'):
  for line in (p/f'{arch}-{mode}.csv.summary.jsonl').read_text().splitlines():
   r=json.loads(line);assert r['valid'];r.update(parse(p/f'{arch}-{mode}.csv-{r["case"]}.naviz'));rows.append(r)
a={(x['architecture'],x['case']):x for x in rows if x['method']=='ids'};b={(x['architecture'],x['case']):x for x in rows if x['method']=='erasure'}
assert a.keys()==b.keys() and len(a)==20
out={}
for k in ('move_batches','atom_moves','total_atom_distance','sum_batch_max_distance','sum_sqrt_batch_max_distance','load_batches','store_batches','atom_transfers','cz_batches','wall_us'):
 x=[a[i][k] for i in a];y=[b[i][k] for i in a]
 out[k]=dict(ids_total=sum(x),erasure_total=sum(y),relative_change_pct=100*(sum(y)/sum(x)-1),better=sum(v<u-1e-6 for u,v in zip(x,y)),worse=sum(v>u+1e-6 for u,v in zip(x,y)),tied=sum(abs(v-u)<=1e-6 for u,v in zip(x,y)))
 print(k,out[k])
(root/'results/processed/end-to-end-quality-summary.json').write_text(json.dumps(dict(metrics=out,rows=rows),indent=2)+'\n')
