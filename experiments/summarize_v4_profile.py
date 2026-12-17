from run_v4_profile import *
from statistics import median,mean
done=[json.loads(x) for x in (out/'progress.jsonl').read_text().splitlines()]
assert len({x['tag'] for x in done})==54
def data(b,m):
 return [r for c in cs for r in read(out/f'{c}-{b}-{m}.csv')]
def gap(x):return 100*(float(x['upper'])/float(x['lower'])-1)
def quant(a,p):return sorted(a)[math.ceil(len(a)*p)-1]
def cert(x):return int(x['certified'])
def reduction(x):return 100*(1-float(x['upper'])/float(x['ids_cost']))
summary=[]
for m in budgets:
 for b in budgets[m]:
  full=data(b,m);assert len(full)==76
  for stage in ['all','gate','storage']:
   idx=[i for i,x in enumerate(full) if stage=='all' or x['stage']==stage]
   a=[full[i] for i in idx];base=[data_row for i,data_row in enumerate(data(10,'stock')) if i in idx]
   ts=[int(x['microseconds'])/1000 for x in a]
   z=dict(mode=m,budget=b,stage=stage,n=len(a),cert=sum(map(cert,a)),gained_vs_stock10=sum(cert(x)>cert(y) for x,y in zip(a,base)),lost_vs_stock10=sum(cert(x)<cert(y) for x,y in zip(a,base)),median_gap_pct=median(map(gap,a)),p90_gap_pct=quant(list(map(gap,a)),.9),mean_reduction_pct=mean(map(reduction,a)),improved=sum(reduction(x)>1e-6 for x in a),p95_ms=quant(ts,.95),over110=sum(t>1.1*b for t in ts),search_s=sum(ts)/1000,median_started=median(int(x['expansions']) for x in a))
   if m=='profile':
    u=[x for x in a if not cert(x)]
    same=[r for i,r in enumerate(data(b,'stock')) if i in idx]
    z.update(cert_disagreements=sum(cert(x)!=cert(y) for x,y in zip(a,same)),uncert=len(u),unfinished_first=sum(int(x['completed'])==0 for x in u),zero_started=sum(int(x['expansions'])==0 for x in u))
    first=[int(x['first_ns'])/1e6 for x in u if int(x['completed'])]
    z['first_ms_conditional']=median(first) if first else None
    shares={k[:-3]:100*sum(int(x[k]) for x in a)/(sum(ts)*1e6) for k in cols}
    shares['other']=100-sum(shares.values());z['time_pct']=shares
   summary.append(z)
p=root/'results/processed/v4-profile-summary.json'
p.write_text(json.dumps(summary,indent=2)+'\n')
lines=['## V4 budget and profiling results','54 valid runs, one observation per condition. Stage order matched by case, type, job count and IDS cost. Aggregate search time excludes native compiler work. Times are wall clock and include scheduling. No holdout or hardware claims.']
for z in summary:
 if z['mode']=='stock' and z['stage']=='all':
  lines.append('{budget} ms, {cert}/76 certificates, {median_gap_pct:.2f}% median gap, {p90_gap_pct:.2f}% P90 gap, {mean_reduction_pct:.4f}% mean local reduction, {over110} over 110%, {search_s:.3f}s search.'.format(**z))
 elif z['mode']=='profile' and z['stage']!='all':
  lines.append('{budget} ms {stage}, {unfinished_first}/{uncert} uncertified without completed expansion, {cert_disagreements} status differences vs stock. Time percentages '.format(**z)+str({k:round(v,2) for k,v in z['time_pct'].items()}))
note('\n\n'.join(lines))
