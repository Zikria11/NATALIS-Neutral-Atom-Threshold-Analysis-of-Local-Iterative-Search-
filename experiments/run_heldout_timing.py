from pathlib import Path
import os,sys,csv,json,time,statistics
root=Path(__file__).resolve().parents[1]
out=root/'results/heldout-timing';out.mkdir(exist_ok=False)
cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
records=[]
for rep in range(4):
 for arch in (('original','wide') if rep%2==0 else ('wide','original')):
  for variant in (('baseline','erasure') if rep%2==0 else ('erasure','baseline')):
   tag=f'{rep}-{arch}-{variant}'
   exe=root/'build'/('heldout-'+variant)/'cert_pilot'
   path=out/(tag+'.csv')
   print('Starting',tag,'CPU',cpu,flush=True)
   start=time.monotonic()
   pid=os.fork()
   if pid==0:
    with (out/(tag+'.log')).open('w') as log:
     os.dup2(log.fileno(),1);os.dup2(log.fileno(),2)
     os.execv(str(exe),[str(exe),str(path),arch])
   _,status,usage=os.wait4(pid,0)
   elapsed=time.monotonic()-start
   if status:raise RuntimeError((tag,status))
   rows=list(csv.DictReader(path.open()))
   ref=list(csv.DictReader((root/'results'/f'heldout-{arch}-{variant}.csv').open()))
   assert len(rows)==len(ref)==360
   keys=set(ref[0])-{'microseconds'}
   mismatch=sum(any(x[k]!=y[k] for k in keys) for x,y in zip(rows,ref))
   assert mismatch==0,(tag,mismatch)
   r=[x for x in rows if x['budget']=='1000']
   rec=dict(rep=rep,arch=arch,variant=variant,cpu=cpu,wall_s=elapsed,cpu_s=usage.ru_utime+usage.ru_stime,peak_rss_kib=usage.ru_maxrss,median_stage_us=statistics.median(int(x['microseconds']) for x in r),sum_stage_us=sum(int(x['microseconds']) for x in r),mismatches=mismatch)
   records.append(rec)
   (out/'measurements.json').write_text(json.dumps(records,indent=2)+'\n')
   print(json.dumps(rec),flush=True)
print('Paired timing suite complete',flush=True)
