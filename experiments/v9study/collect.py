import sys,os,json,csv
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v9'))
import bench as b
orig=b.out;b.out=b.root/'results/v9study'
os.environ['BS9_ALL']='1'
def collect(c):
 z=b.run((c,1,'export',int(c in ('qft-500','graphstate-60','graphstate-200') or 'new-a' in c)))
 assert z['exit']==0 and z['report']['valid']
 p=z['tag']+'.csv'
 assert z['trace']==b.sha(orig/(p+'.naviz'))
 def rows(path):return [tuple(r[k] for k in ('seq','stage','jobs','ids_cost')) for r in csv.DictReader(path.open())]
 a=rows(b.out/p)
 assert a==rows(orig/p) and len(a)==sum(1 for _ in (b.out/(p+'.jsonl')).open())
 return c,len(a)
if __name__=='__main__':
 plan=json.loads((orig/'export-plan.json').read_text())
 assert b.sha(b.exe)==plan['binary']
 cs=[c for c,h in plan['inputs'].items() if b.sha(b.source(c))==h]
 assert len(cs)==17
 with ProcessPoolExecutor(2) as pool:
  for f in as_completed([pool.submit(collect,c) for c in cs]):print(*f.result(),flush=True)
