from pathlib import Path
import subprocess,os,time,resource,csv,json,statistics
root=Path(__file__).resolve().parents[1]
out=root/'results/timing-diagnosis'
out.mkdir(exist_ok=True)
cpu=min(os.sched_getaffinity(0))
os.sched_setaffinity(0,{cpu})
variants=['regeneration','selective']
records=[]
ref={}
for v in variants:
    with (root/'results'/f'{v}-cert.csv').open() as f:
        ref[v]=list(csv.DictReader(f))
keys=set(ref['regeneration'][0])-{'microseconds','replay_generated'}
for rep in range(4):
    for v in (variants if rep%2==0 else variants[::-1]):
        p=out/f'{rep}-{v}.csv'
        log=out/f'{rep}-{v}.log'
        # wait4 returns resource use for this child, not cumulative high-water mark.
        t=time.monotonic()
        with log.open('w') as f:
            proc=subprocess.Popen([str(root/'build'/v/'cert_pilot'),str(p)],cwd=root/'build/baseline',stdout=f,stderr=f)
            _,status,rusage=os.wait4(proc.pid,0)
            proc.returncode=os.waitstatus_to_exitcode(status)
        elapsed=time.monotonic()-t
        if proc.returncode: raise RuntimeError(f'{v} failed: {proc.returncode}')
        rows=list(csv.DictReader(p.open()))
        assert len(rows)==len(ref[v])==1080
        mismatches=sum(any(a[k]!=b[k] for k in keys) for a,b in zip(rows,ref[v]))
        q=[r for r in rows if r['strong']=='1' and r['budget']=='1000']
        rec=dict(rep=rep,variant=v,wall_seconds=elapsed,user_seconds=rusage.ru_utime,sys_seconds=rusage.ru_stime,peak_rss_kib=rusage.ru_maxrss,major_faults=rusage.ru_majflt,minor_faults=rusage.ru_minflt,median_stage_us=statistics.median(int(r['microseconds']) for r in q),sum_stage_us=sum(int(r['microseconds']) for r in q),certified=sum(int(r['certified']) for r in q),mismatches=mismatches,cpu=cpu)
        records.append(rec)
        print(json.dumps(rec),flush=True)
        (out/'measurements.json').write_text(json.dumps(records,indent=2)+'\n')
        if mismatches:raise RuntimeError('deterministic output changed')
print('Diagnosis completed',flush=True)
