from pathlib import Path
import csv,json,os,random,resource,statistics as st,subprocess,time,traceback,math,re,hashlib
root=Path(__file__).resolve().parents[1];build=root/'build/baseline';out=root/'results/v4-validation';inp=root/'benchmarks/v4-validation'
handoff=root/'docs/CONTINUE_IN_NEW_CHAT.md'
def record(s):
 print(s,flush=True)
 with handoff.open('a') as f:f.write('\n'+s+'\n')
def pct(x,p):
 x=sorted(x);i=(len(x)-1)*p;j=int(i);return x[j] if i==j else x[j]+(x[j+1]-x[j])*(i-j)
def run():
 results=json.loads((out/'measurements.json').read_text());manifest=json.loads((inp/'manifest.json').read_text());assert len(results)==180
 # Parse native movement traces with established parser, without old script main.
 source=(root/'experiments/summarize_end_to_end_quality.py').read_text().split('\nrows=[]\n')[0]
 # Single-qubit u instructions do not move atoms; validate and count them separately.
 source=source.replace("elif op is not None:raise ValueError(op)","elif op=='u':m['single_qubit_instructions']=m.get('single_qubit_instructions',0)+1\n  elif op is not None:raise ValueError(op)")
 ns={'__file__':str(root/'experiments/summarize_end_to_end_quality.py')};exec(source,ns);parse=ns['parse']
 by={(z['rep'],z['circuit'],z['mode'],z['budget']):z for z in results}
 report=['## V4 validation completed',f'{len(results)} attempts, {sum(z["exit"]==0 and z["compiler"].get("valid",False) for z in results)} physically valid.',''];summary=[]
 for b in (10,50):
  for kind in ('diagnostic','apply'):
   pairs=[]
   for rep in (1,2):
    for c in manifest:
     c=c['circuit'];a=by[rep,c,'v3_'+kind,b];d=by[rep,c,'v4_'+kind,b];base=by[rep,c,'ids',0]
     if any(x['exit'] or not x['compiler'].get('valid') for x in (a,d,base)):continue
     ar=list(csv.DictReader((out/(a['tag']+'.csv')).open()));dr=list(csv.DictReader((out/(d['tag']+'.csv')).open()))
     if kind=='diagnostic':assert len(ar)==len(dr) and all(all(x[k]==y[k] for k in ('case','stage','jobs','ids_cost')) for x,y in zip(ar,dr)),(rep,c,b)
     pairs.append((a,d,base,ar,dr))
   for i,name in enumerate(('v3','v4')):
    z=[p[i] for p in pairs];rows=[r for p in pairs for r in p[3+i]];ts=[int(r['microseconds'])/1000 for r in rows];pos=[r for r in rows if float(r['ids_cost'])>0];gap=[100*(float(r['upper'])/float(r['lower'])-1) if float(r['lower'])>0 else 0 if float(r['upper'])==0 else math.inf for r in rows]
    if not rows:continue
    result=dict(budget=b,kind=kind,mode=name,pairs=len(pairs),stages=len(rows),cert=sum(int(r['certified']) for r in rows),positive_stages=len(pos),positive_cert=sum(int(r['certified']) for r in pos),mean_reduction_pct=st.mean(100*(1-float(r['upper'])/float(r['ids_cost'])) for r in pos),p95_ms=pct(ts,.95),p90_gap_pct=pct(gap,.9),overruns=sum(t>1.1*b for t in ts),search_s=sum(ts)/1000,wall_s=sum(x['wall_s'] for x in z),compiler_s=sum(x['compiler']['statistics']['totalTime'] for x in z)/1e6,ids_compiler_s=sum(p[2]['compiler']['statistics']['totalTime'] for p in pairs)/1e6,peak_rss_mib=max(x['peak_rss_kib'] for x in z)/1024)
    if not math.isfinite(result['p90_gap_pct']):result['p90_gap_pct']='inf'
    if kind=='apply':
     traces=[parse(out/(x['tag']+'.csv.naviz')) for x in z];bases=[parse(out/(p[2]['tag']+'.csv.naviz')) for p in pairs]
     result['trace_metrics']={k:dict(total=sum(t[k] for t in traces),ids_total=sum(t[k] for t in bases)) for k in traces[0]}
    summary.append(result);report.append(str(result))
 report+=['','Fresh random matching circuits, not independent standard benchmarks. Two randomized repeated processes per fixed circuit; same inputs across algorithms. Applied placement stages may diverge; their certification counts are descriptive and not paired stage effects. Native physical validation only, trace distances are proxies not calibrated hardware performance. No hard real-time guarantee.']
 (root/'results/processed/v4-validation-summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n');(root/'results/processed/v4-validation-summary.md').write_text('\n'.join(report)+'\n');record('\n'.join(report))
try:run()
except Exception:
 record('V4 validation halted, preserve partial data: '+traceback.format_exc());raise
