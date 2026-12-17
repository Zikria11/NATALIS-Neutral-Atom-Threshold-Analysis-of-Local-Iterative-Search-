from pathlib import Path
import csv, json, shlex, subprocess, os, math
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
out=root/'results/comparator-audit';out.mkdir(exist_ok=False)
work=root/'build/comparator-audit';work.mkdir(exist_ok=True)
cmds=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in cmds if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[x for x in args[1:] if x.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not x.startswith('-DTEST_CIRCUITS')]
link=shlex.split(next(x for x in cmds if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link[link.index('-o')+2:]
ref=[r for r in csv.DictReader((root/'results/validation-exact.csv').open()) if r['queue_capacity']=='100' and int(r['case'])<=10]
assert len(ref)==60 and sum(r['exact_complete']=='1' for r in ref)==30
variants={'standard':'standard-comparison/cert_pilot.cpp','linear':'linear-comparison/cert_pilot.cpp','sma':'sma-comparison/cert_pilot.cpp','smaplus':'smaplus-comparison/cert_pilot.cpp','beam':'beam-comparison/cert_pilot.cpp','focal':'focal-comparison/focal.cpp','timed-erasure':'focal-comparison/timed-erasure.cpp'}
summary={}
for name,src in variants.items():
    print('Auditing',name,flush=True)
    s=(root/'build'/src).read_text()
    s=s.replace('2026121519','2026121502').replace('{size_t(6),size_t(10),size_t(14),size_t(18),size_t(24)}','{size_t(4),size_t(6)}').replace('rep<4','rep<5')
    assert '2026121502' in s and 'rep<5' in s
    cpp=work/(name+'.cpp');cpp.write_text(s);obj=work/(name+'.o');exe=work/name
    subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
    subprocess.run([link[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
    path=out/(name+'.csv')
    subprocess.run([str(exe),str(path),'original'],cwd=build,check=True)
    paths=[path]+([Path(str(path)+'.standard.csv')] if name=='standard' else [])
    report={}
    for path in paths:
        r=list(csv.DictReader(path.open()))
        # Group by algorithm and parameter setting to preserve stage ordinal.
        groups={}
        for x in r:
            key=tuple((k,x[k]) for k in ('algorithm','strong','budget','cap','millis') if k in x)
            groups.setdefault(key,[]).append(x)
        for key,z in groups.items():
            assert len(z)==len(ref),(name,key,len(z))
            checked=0;bad=[]
            for i,(x,y) in enumerate(zip(z,ref)):
                assert all(x[k]==y[k] for k in ('case','stage','jobs')),(name,key,i)
                if 'ids_cost' in x:assert abs(float(x['ids_cost'])-float(y['ids_cost']))<=1e-6*max(1,abs(float(y['ids_cost'])))
                if y['exact_complete']!='1' or not math.isfinite(float(x['lower'])):continue
                opt=float(y['exact_cost']);tol=1e-5*max(1,abs(opt));u=float(x['upper']);l=float(x['lower'])
                checked+=1
                if l>opt+tol or u<opt-tol or (x['certified']=='1' and u>1.05*opt+tol):bad.append(dict(index=i,row=x,opt=opt))
            report[str(key)]=dict(checked=checked,violations=len(bad),details=bad)
    summary[name]=report
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(name,'checks',sum(x['checked'] for x in report.values()),'violations',sum(x['violations'] for x in report.values()),flush=True)
print('Comparator audit complete',flush=True)
