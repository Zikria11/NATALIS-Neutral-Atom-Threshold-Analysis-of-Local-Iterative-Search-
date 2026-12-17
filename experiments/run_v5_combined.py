import run_v4_profile as v
from run_v4_profile import *
from statistics import median
v.out=dest=root/'results/v5-combined'
exe.update(audit=root/'build/v5-combined/paper',cache=root/'build/v5-combined/paper')
def test(c,m):
 if m=='audit':os.environ['BS_VERIFY_CACHE']='1'
 else:os.environ.pop('BS_VERIFY_CACHE',None)
 p=dest/f'{c}-50-{m}.csv'
 assert not p.exists()
 z=run((c,50,m,cs.index(c)%2))
 rows=read(p)
 z.update(hits=sum(int(x['hits']) for x in rows),verified=sum(int(x['verified']) for x in rows))
 if m=='audit':assert z['verified']>0 and z['hits']>0
 print(z,flush=True)
 return rows
if __name__=='__main__':
 for c in [cs[0],cs[2]]:test(c,"audit")
 with ProcessPoolExecutor(1) as a,ProcessPoolExecutor(1) as b:
  futures=[(a,b)[cs.index(c)%2].submit(test,c,'cache') for c in cs[::-1]]
  for f in futures:f.result()
 for m,d in [('stock',out),('cache',dest)]:
  rows=[x for c in cs for x in read(d/f'{c}-50-{m}.csv')]
  for s in ['gate','storage']:
   z=[x for x in rows if x['stage']==s]
   print(m,s,len(z),'cert',sum(int(x['certified']) for x in z),'median expansions',median(int(x['expansions']) for x in z),'evaluated',sum(int(x['evaluated']) for x in z),'median gap',median(100*(float(x['upper'])/float(x['lower'])-1) for x in z),'overruns',sum(int(x['microseconds'])>55000 for x in z))
