from bench import *
from collections import Counter
from statistics import median
from report import report
for name in ['fresh','standard','repeat']:report(name)
lines=['# BS-IDS V9 | Certifying unchanged IDS placements','','The verifier tests a 5% bound on the local, window-restricted placement objective. It never applies a new placement. Every paired compilation passed native physical validation and matched the corresponding native IDS movement trace byte for byte. This does not establish whole-circuit optimality or hardware performance.','','## Timed comparisons','','Each method ran three times per circuit with two pinned workers. The plain control uses the single-maximum root test and depth-first search without threshold filtering. V9 adds the two-group bound and conditional filtering. Both compute the same root statistics for logging. The 2 ms per-stage solver deadline is soft. Compiler totals include extraction and CSV work, excluding process setup and separate evidence export. Repeated stages are correlated.','','|Set|Method|Certified|Refuted|Open|Coverage|Compiler s|vs IDS|','|---|---|---:|---:|---:|---:|---:|---:|']
details=[];summ={}
for title,names in [('Fresh',['fresh']),('Standard',['standard','repeat'])]:
 runs=[z for name in names for z in map(json.loads,(out/(name+'.jsonl')).open())]
 def stats(rows,m):
  a=[r for r in rows if r['m']==m]
  stages=[x for r in a for x in csv.DictReader((out/(r['tag']+'.csv')).open())]
  c=Counter(x['status'] for x in stages)
  return dict(n=len(stages),yes=c['certified'],no=c['refuted'],open=c['open'],s=sum(r['report']['statistics']['totalTime'] for r in a)/1e6,search=sum(int(x['us']) for x in stages)/1e6,root=sum(21*float(x['root'])>=20*float(x['ids_cost']) for x in stages),large=sum(int(x['jobs'])>4 for x in stages),large_cert=sum(int(x['jobs'])>4 and x['status']=='certified' for x in stages),reasons=dict(Counter(x['reason'] for x in stages)))
 tab={m:stats(runs,m) for m in ['ids','plain','v9']};summ[title]=tab
 lines.append(f"|{title}|IDS|N/A|N/A|N/A|N/A|{tab['ids']['s']:.3f}|baseline|")
 for k in ['plain','v9']:
  v=tab[k];lines.append(f"|{title}|{k}|{v['yes']}|{v['no']}|{v['open']}|{100*v['yes']/v['n']:.2f}%|{v['s']:.3f}|{100*(v['s']/tab['ids']['s']-1):+.2f}%|")
 v=tab['v9'];diff=100*(v['yes']-tab['plain']['yes'])/v['n']
 rates=[]
 for rep in (1,2,3):
  z=[r for r in runs if r['rep']==rep]
  rates.append(round(100*(stats(z,'v9')['s']/stats(z,'ids')['s']-1),2))
 details.extend(['',f"## {title} circuits",'',f"V9 gained {diff:.2f} percentage points over plain. On stages with more than four jobs it certified {v['large_cert']}/{v['large']}. V9 measured pass time {v['search']:.3f}s. Compiler overhead by repetition {rates}%. Paired times vary with system load and are not hard runtime guarantees.",'','|Input|Stages|Plain certified|V9 certified|V9 refuted|V9 open|V9 vs IDS time|','|---|---:|---:|---:|---:|---:|---:|'])
 for c in sorted(set(x['c'] for x in runs)):
  a=[r for r in runs if r['c']==c];v=stats(a,'v9')
  details.append(f"|{c}|{v['n']}|{stats(a,'plain')['yes']}|{v['yes']}|{v['no']}|{v['open']}|{100*(v['s']/stats(a,'ids')['s']-1):+.2f}%|")
lines+=details+['','## Evidence and limitations','','The standard set is a previously used subset of seven MQT Bench inputs. W-state and QFT contribute 4,536 of 5,249 stages per repetition. Report by circuit alongside pooled ratios. The fresh set consists of eight random graphs and two matching circuits. No fresh qubit count exceeds 120.','','Separate evidence runs on all 17 inputs produced 3,910 certified stages, 168 refutations and 1,429 open stages. The Python verifier replayed all decisive rows. These are separate runs, not checks of every timed decision. Against 120 previously completed small exact references, 100 certificates and 20 refutations agreed with the optimum. The other 30 small stages lack complete references. Seven invalid test claims were rejected. See experiments/v9/README.md for assumptions and verification instructions.','','No novelty, general speed superiority, or journal acceptance claim follows from this pilot.']
(out/'summary.json').write_text(json.dumps(summ,indent=2))
(root/'docs/V9_RESULTS.md').write_text('\n'.join(lines)+'\n')
