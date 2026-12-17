import csv,collections,statistics,math,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def read(name):
    p=root/'results'/name
    return list(csv.DictReader(p.open())) if p.exists() else []
cert=read('validation-cert.csv')
exact=read('validation-exact.csv')
groups=collections.defaultdict(dict)
counts=collections.Counter()
for row in cert:
    setting=(int(row['strong']),int(row['budget']))
    key=(setting,row['case'],row['stage']); counts[key]+=1
    groups[setting][(row['case'],row['stage'],counts[key])]=row
oracles={}
counts.clear()
for row in exact:
    if row['queue_capacity']!='100':continue
    k=(row['case'],row['stage']); counts[k]+=1
    oracles[(*k,counts[k])]=row
def aggregate(rows):
    r=list(rows)
    return dict(stages=len(r),certified=sum(int(x['certified']) for x in r),
      improved=sum(float(x['upper'])<float(x['ids_cost'])-1e-6 for x in r),
      expansions=sum(int(x['expansions']) for x in r),
      evaluated=sum(int(x['evaluated']) for x in r),
      peak_pending=max((int(x['peak_pending']) for x in r),default=0),
      median_us=statistics.median(int(x['microseconds']) for x in r) if r else None)
out={'expected_circuits':30,'expected_stages':180,'cert_rows':len(cert),'exact_rows':len(exact),'groups':{},
     'oracle_stages':len(oracles),'oracle_complete':sum(bool(x['exact_cost']) for x in oracles.values()),
     'oracle_visited':sum(int(x['visited']) for x in oracles.values()),
     'oracle_bound_checks':sum(int(x['bounds_checked']) for x in oracles.values()),
     'oracle_bound_violations':sum(int(x['bound_violations']) for x in oracles.values())}
for setting,rows in sorted(groups.items()):
    report=aggregate(rows.values()); report['by_qubits']={}
    for n in (4,6,8,12,16,20):
        ids=range(1+5*(4,6,8,12,16,20).index(n),6+5*(4,6,8,12,16,20).index(n))
        report['by_qubits'][str(n)]=aggregate(x for k,x in rows.items() if int(k[0]) in ids)
    checked=violations=baseline_disagreements=0
    for key,x in rows.items():
        y=oracles.get(key)
        if not y or not y['exact_cost']:continue
        opt=float(y['exact_cost']); u=float(x['upper']); l=float(x['lower'])
        tol=1e-5*max(1,abs(opt))
        checked+=1
        baseline_disagreements+=abs(float(x['ids_cost'])-float(y['ids_cost']))>tol
        violations+=l>opt+tol or u<opt-tol or (x['certified']=='1' and u>1.05*opt+tol)
    report.update(exact_comparisons=checked,exact_violations=violations,baseline_disagreements=baseline_disagreements)
    out['groups'][str(setting)]=report
out['complete_rows']=len(cert)==1080 and len(exact)==540
print(json.dumps(out,indent=2))
if out['complete_rows']:
    (root/'results/processed/validation-summary.json').write_text(json.dumps(out,indent=2)+'\n')
