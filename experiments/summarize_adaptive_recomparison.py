from pathlib import Path
import csv,json,statistics as st,math,collections,random
root=Path(__file__).resolve().parents[1];results=root/'results';out=results/'processed'
out.mkdir(exist_ok=True)
def q(v,p):
 v=sorted(v);x=(len(v)-1)*p;i=int(x);return v[i]+(v[min(i+1,len(v)-1)]-v[i])*(x-i)
def load(name,n):
 p=results/name/'measurements.json'
 if not p.exists():raise RuntimeError(f'{name}: no measurements')
 m=json.loads(p.read_text())
 if len(m)!=n or any(x['exit']!=0 or x['stages']!=120 for x in m):
  raise RuntimeError(f'{name}: incomplete or failed: {len(m)}/{n}')
 return m
def process(folder,measurements,kind):
 groups=collections.defaultdict(list)
 for m in measurements:
  name=m['algorithm'] if kind=='standard' else m['mode']
  if kind!='standard' and name=='original_erasure':name='v1_paired_control'
  elif kind!='standard':name='v2_'+name
  tag=f"r{m['rep']}-{m['arch']}-{m['budget']}-{m.get('algorithm',m.get('mode'))}"
  rows=list(csv.DictReader((results/folder/(tag+'.csv')).open()))
  assert len(rows)==120
  groups[(name,m['budget'],m['rep'])].append((m,rows))
 stats=collections.defaultdict(list)
 for (name,b,rep),parts in groups.items():
  assert len(parts)==2 and {m['arch'] for m,_ in parts}=={'original','wide'}
  rows=[x for _,r in parts for x in r];times=[int(x['microseconds'])/1000 for x in rows]
  gaps=[100*(float(x['upper'])/float(x['lower'])-1) if float(x['lower'])>0 else math.inf for x in rows]
  reduction=[100*(1-float(x['upper'])/float(x['ids_cost'])) for x in rows]
  stats[(name,b)].append(dict(rep=rep,cert=sum(int(x['certified']) for x in rows),mean_reduction_pct=st.mean(reduction),improved=sum(x>1e-7 for x in reduction),worse=sum(x<-1e-7 for x in reduction),median_gap_pct=st.median(gaps),p90_gap_pct=q(gaps,.9),search_s=sum(times)/1000,p95_ms=q(times,.95),overrun_count=sum(t>1.1*b for t in times),wall_s=sum(m['wall_s'] for m,_ in parts),cpu_s=sum(m['cpu_s'] for m,_ in parts),peak_rss_kib=max(m['peak_rss_kib'] for m,_ in parts),expansions=sum(int(x['expansions']) for x in rows)))
 return stats
a=load('controlled-multiobjective',168);b=load('adaptive-erasure',40)
audit=json.loads((results/'adaptive-erasure/audit.json').read_text())
assert len(audit)==4 and all(x['checks']==30 and not x['violations'] for x in audit)
groups={**process('controlled-multiobjective',a,'standard'),**process('adaptive-erasure',b,'adaptive')}
table=[]
for (name,budget),reps in groups.items():
 row=dict(algorithm=name,budget_ms=budget,repetitions=len(reps))
 for key in reps[0]:
  if key!='rep':row[key]=st.median(x[key] for x in reps)
 row['replicates']=reps;table.append(row)
# Pareto across objective medians; separate batches, descriptive not randomized head-to-head.
def vec(r):return (-r['cert'],-r['mean_reduction_pct'],r['median_gap_pct'],r['p90_gap_pct'],r['wall_s'],r['p95_ms'],r['peak_rss_kib'])
def dominates(x,y):return all(a<=b for a,b in zip(vec(x),vec(y))) and any(a<b for a,b in zip(vec(x),vec(y)))
for row in table:
 row['dominated_by']=[x['algorithm'] for x in table if x['budget_ms']==row['budget_ms'] and x is not row and dominates(x,row)]
 row['pareto']=not row['dominated_by']
table.sort(key=lambda x:(x['budget_ms'],-x['cert'],x['algorithm']))
(out/'adaptive-recomparison.json').write_text(json.dumps(table,indent=2,allow_nan=False)+'\n')
fields=[k for k in table[0] if k!='replicates']
with (out/'adaptive-recomparison.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(table)
lines=['# Adaptive BS-IDS recomparison','', 'All 168 controlled baseline and 40 adaptive processes completed. 120 exact-reference checks passed before adaptive runs.','', 'Metrics are medians across repetitions of the same 240 placement instances. Controlled baselines and adaptive variants ran in separate randomized blocks; machine drift is possible. Soft deadlines; peak RSS is measured, not a matched cap.','']
for budget in (10,50):
 lines+= [f'## {budget} ms nominal budget','','|Algorithm|Cert / 240|Mean cost reduction %|Median gap %|P90 gap %|Wall s|Peak RSS MiB|Pareto|','|---|---:|---:|---:|---:|---:|---:|---|']
 for r in table:
  if r['budget_ms']==budget:lines.append(f"|{r['algorithm']}|{r['cert']:g}|{r['mean_reduction_pct']:.3f}|{r['median_gap_pct']:.3f}|{r['p90_gap_pct']:.3f}|{r['wall_s']:.3f}|{r['peak_rss_kib']/1024:.2f}|{'yes' if r['pareto'] else 'no'}|")
 lines+=['']
lines+=['## Interpretation guardrails','Compare v2 adaptive with pure dive, pure proof, fixed alternation, and paired v1 before attributing any gain to adaptation. Compare against SMA*+, DPS/EES and beam methods. Do not claim state of the art or strict memory matching. Reused diagnostic set, adaptations rather than optimized published code, no calibrated end-to-end fidelity.','']
(out/'adaptive-recomparison.md').write_text('\n'.join(lines))
print('\n'.join(lines))
