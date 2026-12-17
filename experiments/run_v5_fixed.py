import run_v5_replay as r
from run_v5_replay import *
r.work=base=root/'results/v5-fixed';r.binary=root/'build/v5-fixed/paper'
def loadpath(folder,key):
 return {i:json.loads(v) for i,v in [line.split(' ',1) for line in (folder/(key+'.csv.paths')).read_text().splitlines()]}
def ref(rep):return dest/f'graph-24-{rep}-v5-apply.csv.naviz'
def trace(key):return base/(key+'.csv.naviz')
def fixed(rep,paths):
 return [(k,dict(z,path=paths[k])) for k,z in specs(rep,'apply') if k in paths]
known=loadpath(work,'8798462fbc60')
def replay(rep,paths):
 a=fixed(rep,paths)
 keys=[trial(a[:i+1]) for i in range(len(a))]
 if len(a)==len(specs(rep,'apply')) and keys[-1] and sha(trace(keys[-1]))==sha(ref(rep)):
  print('Matched',rep,keys,flush=True)
  (base/f'r{rep}.json').write_text(json.dumps(keys));return True
 return False
if __name__=='__main__':
 assert os.access(r.binary,os.X_OK)
 replay(1,known)
 for rank in range(10):
  a=specs(3,'apply');a[0][1]['path']=known['3'];a[1][1]['rank']=rank
  t=trial(a)
  if not t:break
  if sha(trace(t))==sha(ref(3)):
   replay(3,loadpath(base,t));break
 for v in [5,4,8,3,9,2,1,0,10,11,12]:
  path=known['3'].copy();path[3]=v
  a=specs(2,'apply');a[0][1]['path']=path
  t=trial(a[:1])
  if not t or trace(t).read_text().splitlines()[:350]!=ref(2).read_text().splitlines()[:350]:continue
  print('found',path,flush=True)
  for i in range(4):
   for j in range(4):
    a[1][1]['rank']=i;a[2][1]['rank']=j
    t=trial(a)
    if not t:break
    if sha(trace(t))==sha(ref(2)):
     replay(2,loadpath(base,t));raise SystemExit
  break
