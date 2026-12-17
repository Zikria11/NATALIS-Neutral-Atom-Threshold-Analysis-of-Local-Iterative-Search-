import copy,json,sys
from pathlib import Path
from check import audit,check,f
import csv
from collections import Counter
def tests(folder):
 a=[json.loads(line) for line in (folder/'audit.jsonl').open()]
 rows=list(csv.DictReader((folder/'audit.csv').open()))
 exact=list(csv.DictReader((folder/'reference.csv').open()))
 assert len(rows)==len(exact)==len(a)==150
 result=Counter()
 for x,y,z in zip(rows,exact,a):
  assert all(x[k]==y[k] for k in ('case','stage','jobs','ids_cost'))
  if y['complete']!='1':continue
  opt=f(float(y['optimum']));u=z['cost']
  assert f(float(x['pair']))<=opt and f(float(x['root']))<=opt<=u
  if x['status']=='certified':assert 20*u<=21*opt
  if x['status']=='refuted':assert opt<=f(float(x['alternative'])) and 20*u>21*opt
  result[x['status']]+=1
 assert sum(result.values())==120
 print('Exact reference comparison',dict(result))
 def bad(z,**changes):
  try:audit(dict(z,**changes))
  except AssertionError:return
  raise RuntimeError('invalid certificate accepted')
 yes=next(x for x in a if x['status']=='certified')
 no=next(x for x in a if x['status']=='refuted')
 bad(yes,cost=yes['cost']+1)
 bad(yes,ids=[-1]*len(yes['ids']))
 bad(no,witness=no['ids'])
 bad(no,status='certified',witness=[])
 bad(yes,status='refuted',witness=yes['ids'])
 bad(yes,stage='bad')
 # Exactly 5% vs just beyond, with compatible moves and nonzero group cost.
 z=dict(stage='storage',table=[[[20.,[0,0,0,0,1.]],[19.,[0,0,1,0,1.]]]],cost=21.,ids=[0],witness=[],status='certified')
 audit(z);z['table'][0][1][0]=18.99
 z['table'][0][1][0]=f(z['table'][0][1][0])
 bad(z);audit(dict(z,status='refuted',witness=[1]))
 print('Seven invalid claims rejected, boundary controls passed')
if __name__=='__main__':tests(Path(sys.argv[1]))
