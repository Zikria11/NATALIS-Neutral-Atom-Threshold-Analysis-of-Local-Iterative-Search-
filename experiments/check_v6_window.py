from run_v5_fixed import *
import os
v6=root/'build/v6-window/paper'
d=root/'results/v6-window'
report=json.loads((root/'results/processed/v5-replay.json').read_text())
for rep in [1,2,3]:
 run=report['runs'][str(rep)];paths=loadpath(base,run[-1]['key'])
 f=d/f'paths{rep}.json';f.write_text(json.dumps(paths))
 p=d/f'forced{rep}.csv'
 with (d/f'forced{rep}.log').open('w') as log:
  subprocess.run([str(v6),str(p),str(arch),str(inp/'graph-24.qasm'),'8','50','apply'],cwd=build,env={**os.environ,'REPLAY_PATHS':str(f)},stdout=log,stderr=log,check=True)
 z=json.loads(Path(str(p)+'.json').read_text())
 assert z['valid'] and sha(Path(str(p)+'.naviz'))==sha(ref(rep))
 prev=report['baseline']['segments']
 for x,y in zip(z['decisions'],run,strict=True):
  assert int(y['row'])==x['row']
  i=x['layer']+int(x['storage']);now=y['metrics']['segments']
  expected=sum(now[i:i+2])-sum(prev[i:i+2])
  actual=x['after']-x['before']
  print(rep,x['row'],actual,expected,x['take'],flush=True)
  assert abs(actual-expected)<1e-6
  prev=now
