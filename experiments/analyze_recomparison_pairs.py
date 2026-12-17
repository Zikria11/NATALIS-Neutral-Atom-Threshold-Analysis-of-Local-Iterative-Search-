"""Analysis only: do not start or modify any benchmark. Run after requested batch completes."""
import argparse, collections, csv, json, math, random, statistics as st
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def quantile(v,p):
    v=sorted(v); t=(len(v)-1)*p; i=int(t)
    return v[i]+(v[min(i+1,len(v)-1)]-v[i])*(t-i)
def read_batch(batch):
    adaptive=batch=='adaptive'
    folder=ROOT/'results'/('adaptive-erasure' if adaptive else 'controlled-multiobjective')
    ms=json.loads((folder/'measurements.json').read_text())
    expected=40 if adaptive else 168
    assert len(ms)==expected and all(m['exit']==0 and m['stages']==120 for m in ms),'Batch incomplete or failed'
    records=collections.defaultdict(dict)
    for m in ms:
        a=m['mode' if adaptive else 'algorithm']; b=m['budget']; rep=m['rep']; arch=m['arch']
        tag=f'r{rep}-{arch}-{b}-{a}'
        rows=list(csv.DictReader((folder/(tag+'.csv')).open()))
        assert len(rows)==120
        for i,r in enumerate(rows):
            k=(rep,arch,i)
            assert k not in records[a,b]
            records[a,b][k]=r
    return records,('original_erasure' if adaptive else 'erasure')
def metrics(r):
    u,l,base=map(float,(r['upper'],r['lower'],r['ids_cost']))
    assert base>0 and l>0 and u>0
    return (100*int(r['certified']),100*(1-u/base),100*(u/l-1),int(r['microseconds'])/1000)
def compare(a,b):
    assert a.keys()==b.keys()
    clusters=collections.defaultdict(list); byarch=collections.defaultdict(list); wins=collections.Counter()
    for key,r in a.items():
        y=b[key]
        assert all(r[k]==y[k] for k in ('case','stage','jobs','ids_cost')),(key,r,y)
        diff=[x-z for x,z in zip(metrics(r),metrics(y))]
        clusters[int(r['case'])].append(diff);byarch[key[1]].append(diff)
        wins['candidate_only_cert']+=int(r['certified']=='1' and y['certified']=='0')
        wins['reference_only_cert']+=int(y['certified']=='1' and r['certified']=='0')
        tol=1e-6*max(1,float(r['ids_cost']))
        delta=float(y['upper'])-float(r['upper'])
        wins['candidate_lower_cost']+=int(delta>tol)
        wins['reference_lower_cost']+=int(delta<-tol)
    names=('cert_pp','cost_reduction_pp','gap_pp','latency_ms')
    means=lambda rows:[st.mean(v) for v in zip(*rows)]
    cl=[(len(v),[sum(z) for z in zip(*v)]) for v in clusters.values()]
    rng=random.Random(2026121523); boot=[]
    for _ in range(5000):
        sample=rng.choices(cl,k=len(cl)); n=sum(t[0] for t in sample)
        boot.append([sum(t[1][i] for t in sample)/n for i in range(4)])
    vals=means([r for v in clusters.values() for r in v])
    return dict(n_pairs=len(a),n_circuit_clusters=len(cl),delta=dict(zip(names,vals)),ci95={n:[quantile([r[i] for r in boot],p) for p in (.025,.975)] for i,n in enumerate(names)},by_arch={a:dict(zip(names,means(v))) for a,v in byarch.items()},discordance=dict(wins))
def main():
    ap=argparse.ArgumentParser();ap.add_argument('batch',choices=['controlled','adaptive']);args=ap.parse_args()
    rec,ref=read_batch(args.batch); out={}
    for (name,budget),a in rec.items():
        if name==ref:continue
        out[f'{name}:{budget}']=compare(a,rec[ref,budget])
    if args.batch=='adaptive':
        for (name,budget),a in rec.items():
            if name not in ('adaptive',):continue
            for other in ('dive','proof','fixed_alternation'):
                out[f'{name}_vs_{other}:{budget}']=compare(a,rec[other,budget])
    dst=ROOT/'results'/'processed'/f'{args.batch}-paired-analysis.json'
    dst.write_text(json.dumps(dict(reference=ref,notes='Candidate minus reference; positive certificate and reduction favorable, negative gap and latency favorable. Circuit-cluster bootstrap across both architectures and all repetitions; descriptive only, reused diagnostic dataset and no multiplicity adjustment.',comparisons=out),indent=2,allow_nan=False)+'\n')
    print(dst)
    for k,v in sorted(out.items()):
        print(k, {n:round(x,3) for n,x in v['delta'].items()},'cert CI',*[round(x,3) for x in v['ci95']['cert_pp']],'reduction CI',*[round(x,3) for x in v['ci95']['cost_reduction_pp']])
if __name__=='__main__':main()
