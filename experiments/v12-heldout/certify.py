"""Run native strict IDS twice and verify claims independently. Output dirs must be new."""
from bench import root,exe,sha,arch as default_arch
import sys
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[1]/"v9"))
from check import check
import argparse,csv,json,subprocess,os
from pathlib import Path
from collections import Counter
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('qasm',type=Path)
 ap.add_argument('output',type=Path)
 ap.add_argument('--arch',type=Path,default=default_arch)
 ap.add_argument('--ms',type=int,default=2,help='soft solver budget per stage in ms')
 args=ap.parse_args()
 if not 1<=args.ms<=60000:ap.error('--ms must be 1 through 60000')
 q=args.qasm.resolve(strict=True);arch=args.arch.resolve(strict=True)
 d=args.output.resolve()
 if not exe.is_file():ap.error('Build with python3 experiments/v12-heldout/build.py paper first')
 d.mkdir(parents=True,exist_ok=False)
 traces=[]
 for name,mode in [('ids','-1'),('cert','4')]:
  p=d/(name+'.csv')
  env={k:v for k,v in os.environ.items() if k not in ['BS9_ALL','BS9_EXPORT']}
  if mode=='4':env['BS9_EXPORT']=str(d/'cert.csv.jsonl')
  with (d/(name+'.log')).open('w') as log:
   subprocess.run([str(exe),str(p),str(arch),str(q),mode,str(args.ms),'diagnostic'],cwd=root/'build/baseline',stdout=log,stderr=log,check=True,env=env)
  if not json.loads((d/(name+'.csv.json')).read_text())['valid']:raise RuntimeError('Native validation failed')
  traces.append(sha(d/(name+'.csv.naviz')))
 if traces[0]!=traces[1]:raise RuntimeError('Trace mismatch')
 with (d/'cert.csv').open() as f:rows=list(csv.DictReader(f))
 if not rows:raise RuntimeError('No eligible placement stages')
 check(d/'cert.csv.jsonl')
 result=dict(qasm=sha(q),architecture=sha(arch),binary=sha(exe),trace=traces[0],trace_match=True,solver_ms=args.ms,stages=len(rows),counts=Counter(x['status'] for x in rows),scope='5% threshold on windowed local placement objective only',evidence=sha(d/'cert.csv.jsonl'),csv=sha(d/'cert.csv'))
 (d/'verified.json').write_text(json.dumps(result,indent=2)+'\n')
 print('Trace identical. Independent replay complete.',dict(result['counts']))
if __name__=='__main__':main()
