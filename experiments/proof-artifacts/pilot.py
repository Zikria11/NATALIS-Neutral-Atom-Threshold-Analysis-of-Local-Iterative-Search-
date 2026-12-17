"""Fixed convenience pilot using already-seen tables and selected new V14 gains."""
import copy,csv,json,time,traceback
from pathlib import Path
from collections import Counter,defaultdict
from proof import produce,verify,digest,FORMAT
base=Path('results/v9study')
out=Path('results/proof-artifacts-pilot')
out.mkdir(exist_ok=False)
gains=[('new-a-80',24),('new-match-24',3),('qaoa-50',97),('vqe_two_local-50',85),('vqe_two_local-50',182),('vqe_two_local-50',198)]
selection=[(f'{a}_1_export.csv.jsonl',i,'v14-gain','certified') for a,i in gains]
quota=Counter()
for p in sorted(base.glob('*_export.csv')):
 with p.open() as f:
  for x in csv.DictReader(f):
   r=x['reason'];k=(p.name+'.jsonl',int(x['seq']))
   if r not in ('root','filter','tree','witness') or quota[r]>=3 or any(a==k[0] and i==k[1] for a,i,_,_ in selection):continue
   quota[r]+=1;selection.append((*k,r,x['status']))
assert len(selection)==18,(selection,quota)
(out/'plan.json').write_text(json.dumps(selection,indent=2))
wanted=defaultdict(dict)
for a,i,tag,st in selection:wanted[a][i]=(tag,st)
models={}
for a,keys in wanted.items():
 with (base/a).open() as f:
  for l in f:
   # Already-exported sequence is in the record. Parse only needed rows if all are sequential.
   z=json.loads(l);i=z['seq']
   if i in keys:models[(a,i)]=z
   if all((a,s) in models for s in keys):break
assert len(models)==len(selection)
claims={}
for p in (base/'claims.jsonl',Path('results/v14/claims.jsonl')):
 for l in p.open():
  z=json.loads(l)
  if z['status']=='refuted':claims[(Path(z['file']).name,z['seq'])]=z['witness']
def save(p,z):p.write_text(json.dumps(z,separators=(',',':'),allow_nan=False)+'\n')
def reject(m,p,label):
 try:verify(m,p)
 except (AssertionError,ValueError,KeyError,TypeError,IndexError):return label
 raise AssertionError('accepted invalid proof: '+label)
def split_mutation(node):
 if node[0]=='split':
  if node[1]:node[1].pop();return True
 return False
records=[]
for j,(a,i,tag,st) in enumerate(selection):
 z=models[(a,i)];z.update(status=st,witness=(claims[(a,i)] if st=='refuted' else []))
 record={'case':j,'source':a,'seq':i,'tag':tag,'status':st}
 try:
  t=time.perf_counter();m,p=produce(z);record['generate_s']=time.perf_counter()-t
  t=time.perf_counter();record['rules']=verify(m,p);record['verify_s']=time.perf_counter()-t
  save(out/f'{j:02d}.model.json',m);save(out/f'{j:02d}.proof.json',p)
  record['model_bytes']=(out/f'{j:02d}.model.json').stat().st_size
  record['proof_bytes']=(out/f'{j:02d}.proof.json').stat().st_size
  bad=copy.deepcopy(p);bad['model_sha256']='0'*64
  tests=[reject(m,bad,'fingerprint')]
  if st=='refuted':
   bad=copy.deepcopy(p);bad['witness']=m['ids']
   tests.append(reject(m,bad,'non-cheaper witness'))
   bad={'format':FORMAT,'model_sha256':digest(m),'status':'certified','rounds':[],'terminal':['root']}
   tests.append(reject(m,bad,'false root'))
   drop=[[] for _ in m['table']];drop[0]=[p['witness'][0]]
   bad['rounds']=[drop];bad['terminal']=['empty']
   tests.append(reject(m,bad,'unsound elimination'))
  else:
   bad=copy.deepcopy(p)
   if split_mutation(bad['terminal']):tests.append(reject(m,bad,'missing branch'))
   bad=copy.deepcopy(p);bad['rounds'].insert(0,[[len(row)] for row in m['table']])
   tests.append(reject(m,bad,'invalid option index'))
  record['negative_tests']=tests;record['passed']=True
 except Exception as e:
  record.update(passed=False,error=repr(e));traceback.print_exc()
 records.append(record);print(json.dumps(record),flush=True)
save(out/'summary.json',records)
assert all(r['passed'] for r in records)
