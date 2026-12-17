import json,os,subprocess,time,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=root/'results/compiler-smoke';out.mkdir(exist_ok=True)
results=[]
def run(name,cmd,cwd,timeout=180):
    start=time.monotonic()
    with (out/(name+'.log')).open('w') as f:
        try:
            p=subprocess.run([str(x) for x in cmd],cwd=cwd,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,env={**os.environ,'MPLBACKEND':'Agg'})
            status=p.returncode
        except subprocess.TimeoutExpired:status='timeout'
    results.append(dict(name=name,status=status,wall_s=time.monotonic()-start))
    (out/'status.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results[-1],flush=True)
zac=root/'upstream/comparators/ZAC';zap=root/'upstream/comparators/ZAP';power=root/'upstream/comparators/PowerMove'
spec=json.loads((zac/'exp_setting/test.json').read_text())
spec['animation']=False;spec['zac_setting'][0]['dir']=str(out/'zac-output')+'/'
p=out/'zac-spec.json';p.write_text(json.dumps(spec))
run('ZAC',[root/'envs/zac/bin/python','run.py',p],zac)
spec=json.loads((zap/'setting/default.json').read_text());spec['animation']=False;spec['output_dir']='bsids_smoke'
p=zap/'setting/bsids_smoke.json';p.write_text(json.dumps(spec))
run('ZAP',[root/'envs/zap/bin/python','run.py','bsids_smoke'],zap)
# PowerMove has no documented CLI; invoke its published move compiler API directly.
run('PowerMove-deps',['uv','pip','install','--python',root/'envs/zac/bin/python','networkx'],power)
run('PowerMove',[root/'envs/zac/bin/python','-c','import random,json; random.seed(20261215); from mvqc import mvqc; print("RESULT",json.dumps(mvqc([{(0,1),(2,3)},{(0,2),(1,3)}],4,4,True)))'],power)
