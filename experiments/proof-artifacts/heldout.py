"""Explicit offline proofs for the four fixed V14 prospective gains versus V12."""
from pathlib import Path
import json,time
from proof import produce,verify
root=Path('results/v14-heldout')
out=Path('results/proof-artifacts-heldout');out.mkdir(exist_ok=False)
summary=json.loads((root/'summary.json').read_text())
sel=[(c['c'],c['seq']) for c in summary['changes'] if c['v12']==['open']*3 and c['v14']==['certified']*3 and c['export']=='certified']
assert len(sel)==4
records=[]
for j,(c,i) in enumerate(sel):
 with (root/(c+'_4_export.csv.jsonl')).open() as f:
  for l in f:
   z=json.loads(l)
   if z['seq']==i:break
  else:raise AssertionError((c,i))
 assert z['status']=='certified'
 t=time.perf_counter();m,p=produce(z);gen=time.perf_counter()-t
 t=time.perf_counter();rules=verify(m,p);dur=time.perf_counter()-t
 for label,data in [('model',m),('proof',p)]:
  (out/f'{j:02d}.{label}.json').write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
 records.append(dict(circuit=c,seq=i,rules=rules,generate_s=gen,verify_s=dur,proof_bytes=(out/f'{j:02d}.proof.json').stat().st_size))
 print(records[-1],flush=True)
(out/'summary.json').write_text(json.dumps(records,indent=2)+'\n')
