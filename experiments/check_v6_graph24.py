from run_v6_fresh import *
import run_v6_fresh as v
v.inp=root/'benchmarks/v5-holdout'
v.dest=root/'results/v6-window'
source=(root/'experiments/summarize_end_to_end_quality.py').read_text().split('\nrows=[]\n')[0].replace("elif op is not None:raise ValueError(op)","elif op=='u':pass\n  elif op is not None:raise ValueError(op)")
ns={'__file__':__file__};exec(source,ns);parse=ns['parse']
def score(p):return parse(p)['sum_sqrt_batch_max_distance']
results=[]
for rep in [1,2,3]:
 z=trial(('graph-24',rep,'v6','apply',1))
 assert not z['exit'] and z['report']['valid']
 p=v.dest/(z['tag']+'.csv.naviz');q=root/f'results/v5-holdout/graph-24-{rep}-ids-diagnostic.csv.naviz'
 z['delta']=100*(score(p)/score(q)-1);z['same']=sha(p)==sha(q)
 print(rep,z['delta'],z['same'],[(x['row'],x['take']) for x in z['report']['decisions']])
 results.append(z)
(root/'results/processed/v6-graph24.json').write_text(json.dumps(results,indent=2))
