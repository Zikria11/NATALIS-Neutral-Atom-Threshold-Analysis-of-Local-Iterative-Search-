import json,sys,subprocess,hashlib,time,os
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parents[2];old=root/'results/v9study';out=root/'results/smt-reference-extended';d=Path(__file__).resolve().parent
p=json.load((out/'plan.json').open());samples=p['samples'];wanted=defaultdict(dict)
for i,z in enumerate(samples):wanted[z['file']][z['seq']]=(i,z)
for f,ws in wanted.items():
 for k,line in enumerate((old/f).open(),1):
  if k in ws:
   i,z=ws[k];assert hashlib.sha256(line.encode()).hexdigest()==z['sha256']
   (out/f'{i:02d}.json').write_text(line)
for i,z in enumerate(samples):
 file=out/f'{i:02d}.json';assert file.exists()
 cmd=['prlimit','--as=1258291200','--',sys.executable,str(d.parent/'smt-reference/solve.py'),str(file)]
 t=time.monotonic()
 try:
  r=subprocess.run(cmd,capture_output=True,text=True,timeout=p['process_wall_timeout_s'])
  if r.returncode==0:res=json.loads(r.stdout)
  else:res=dict(result='error',exit=r.returncode,stderr=r.stderr[-1500:])
 except subprocess.TimeoutExpired:res=dict(result='wall-timeout')
 res.update(z,index=i,wall_s=time.monotonic()-t)
 if z['expected']=='certified' and res['result']=='sat' or z['expected']=='refuted' and res['result']=='unsat':
  res['contradiction']=True
 with (out/'progress.jsonl').open('a') as f:f.write(json.dumps(res)+'\n')
 print(i+1,len(samples),z['file'],z['seq'],z['expected'],res['result'],round(res['wall_s'],2),flush=True)
 if res.get('contradiction'):raise RuntimeError('decisive disagreement with audited control')
