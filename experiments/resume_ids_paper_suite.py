from pathlib import Path
import json,csv,os,resource,shlex,subprocess,time,statistics as st,traceback
root=Path(__file__).resolve().parents[1];build=root/'build/baseline';work=root/'build/ids-paper';work.mkdir(exist_ok=True)
inputs=root/'benchmarks/ids-paper';out=root/'results/ids-paper';out.mkdir(exist_ok=True)
handoff=root/'docs/CONTINUE_IN_NEW_CHAT.md'
def record(s):
 print(s,flush=True)
 with handoff.open('a') as f:f.write('\n'+s+'\n')
def run():
 manifest=json.loads((inputs/'manifest.json').read_text());ready=[r for r in manifest['circuits'] if r['status']=='ready']
 assert len(ready)==25
 for name in ('v1','v2','v3','smaplus','focal','beam'):assert (work/name).is_file()
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 results=json.loads((out/"measurements.json").read_text())
 # First full published-size graphstate 60, then smaller original-suite cases for paired diagnostics.
 # Full Table 1 baseline and v3 application at 10ms; separate diagnostic block checks same IDS tree.
 configs=[('ids','v3',-1,0,'diagnostic'),('v3_apply10','v3',4,10,'apply')]
 first=['graphstate-60','graphstate-80','graphstate-100','vqe_two_local-50','qaoa-50','wstate-500','qft-500','qpeexact-500']
 order=sorted(ready,key=lambda x:(first.index(x['name']) if x['name'] in first else len(first),x['qubits'],x['name']))
 def execute(r,c):
  label,family,selector,budget,apply=c;tag=r['name']+'-'+label;p=out/(tag+'.csv')
  existing=next((x for x in results if x['circuit']==r['name'] and x['algorithm']==label),None)
  if existing is not None:return existing
  cmd=['/usr/bin/timeout','-k','10s','600s',str(work/family),str(p),str(inputs/'architecture.json'),str(inputs/(r['name']+'.qasm')),str(selector),str(budget),apply]
  start=time.monotonic()
  with (out/(tag+'.log')).open('wb') as f:
   pid=os.fork()
   if pid==0:
    try:
     os.chdir(build);os.dup2(f.fileno(),1);os.dup2(f.fileno(),2)
     resource.setrlimit(resource.RLIMIT_AS,(2500*1024**2,2500*1024**2))
     os.execv(cmd[0],cmd)
    finally:os._exit(127)
   _,status,usage=os.wait4(pid,0)
  rows=list(csv.DictReader(p.open())) if p.exists() else []
  report=Path(str(p)+'.json');info=json.loads(report.read_text()) if report.exists() else {}
  row=dict(circuit=r['name'],algorithm=label,exit=os.waitstatus_to_exitcode(status),wall_s=time.monotonic()-start,cpu_s=usage.ru_utime+usage.ru_stime,peak_rss_kib=usage.ru_maxrss,stage_rows=len(rows),cert=sum(int(x['certified']) for x in rows),mean_reduction_pct=100*st.mean(1-float(x["upper"])/float(x["ids_cost"]) for x in rows if float(x["ids_cost"])>0) if any(float(x["ids_cost"])>0 for x in rows) else None,positive_cost_stages=sum(float(x["ids_cost"])>0 for x in rows),zero_cost_stages=sum(float(x["ids_cost"])==0 for x in rows),compiler=info)
  if rows:
   gaps=[100*(float(x['upper'])/float(x['lower'])-1) for x in rows if float(x['lower'])>0]
   row['median_gap_pct']=st.median(gaps) if gaps else None
  results.append(row);(out/'measurements.json').write_text(json.dumps(results,indent=2)+'\n')
  print(f'IDS paper run {len(results)}',row,flush=True)
  if row['exit']!=0:record(f"IDS paper failure/timeout: {tag}, exit {row['exit']}; log results/ids-paper/{tag}.log. Retained partial data, not counted as successful.")
  return row
 # Smoke test actual architecture & parser using published-size graphstate.
 assert order and order[0]['name']=='graphstate-60'
 base=execute(order[0],configs[0])
 if base['exit']!=0:raise RuntimeError('Original IDS graphstate-60 baseline failed: inspect parser/geometry before other runs')
 cand=execute(order[0],configs[1])
 if cand['exit']!=0:raise RuntimeError('V3 graphstate-60 actual placement application failed')
 
 # Comparators on identical original-IDS placements for published graphstate60/100 and VQE50/QAOA50.
 diagnostic=[('v1','v1',0,10,'diagnostic'),('v2','v2',3,10,'diagnostic'),('v3','v3',4,10,'diagnostic'),('smaplus1000','smaplus',1000,10,'diagnostic'),('ees','focal',2,10,'diagnostic'),('cabs','beam',2,10,'diagnostic')]
 for r in order:
  if r['name']!='graphstate-60':
   for c in configs:execute(r,c)
  if r['name'] in {'graphstate-60','graphstate-100','vqe_two_local-50','qaoa-50'}:
   for c in diagnostic:execute(r,c)
 # Keep report honestly segregated (actual output vs diagnostics; partial failures included).
 lines=['## IDS-paper benchmark phase completed','',f'{len(results)} processes attempted; {sum(x["exit"]==0 for x in results)} completed successfully. See results/ids-paper/measurements.json and benchmarks/ids-paper/manifest.json.','', '|Circuit|Configuration|Exit|Wall s|RSS MiB|Stage rows|Cert|Mean reduction %|','|---|---|---:|---:|---:|---:|---:|---:|']
 for r in results:lines.append(f"|{r['circuit']}|{r['algorithm']}|{r['exit']}|{r['wall_s'] if r['wall_s'] is not None else 'NA'}|{r['peak_rss_kib']/1024 if r['peak_rss_kib'] is not None else 'NA'}|{r['stage_rows']}|{r['cert']}|{r['mean_reduction_pct'] if r['mean_reduction_pct'] is not None else 'NA'}|")
 lines+=['','Limitations: regenerated circuits, inferred QFT approximation and omitted final measurements, reconstructed geometry/AOD settings, 600s wall timeout and 2.5GiB virtual-address cap (not RSS cap), strict routing, local certificates only. Actual applied v3 stages differ from original IDS. Diagnostic configurations retain IDS mapping; compare stage rows only after matching inputs. No independent logical equivalence or calibrated rearrangement time measured yet. Percentage improvements exclude zero-cost IDS stages; counts reported in JSON. Recovered QAOA50 application compiler report lacks external wall/CPU/RSS because the earlier Python aggregation failed after process exit.']
 (root/'results/processed/ids-paper-summary.md').write_text('\n'.join(lines)+'\n');record('\n'.join(lines))
try:run()
except Exception:
 record('IDS-paper experiment halted: '+traceback.format_exc());raise
