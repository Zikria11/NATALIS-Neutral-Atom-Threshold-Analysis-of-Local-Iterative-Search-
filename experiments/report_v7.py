from run_v7_fresh import *
res=json.loads((root/'results/processed/v7-fresh.json').read_text())
s=res['overall'];x=s['v6'];y=s['v7'];ids=s['ids']
def diff(a,b):return 100*(a/b-1)
lines=['## V7 selective activation results','All 90 runs passed native physical validation. The ten fresh synthetic inputs each ran three times per method. Repeated runs are not independent circuit samples. Compiler time excludes setup. Movement is the sum across movement batches of the square root of the longest atom displacement per batch. Lower is better.','', '|Method|Compiler s|Wall s|Search s|Certified stages|Movement vs IDS|Better / equal / worse vs IDS|Peak MiB|','|---|---:|---:|---:|---:|---:|---:|---:|']
for k in ['ids','v6','v7']:
 a=s[k];cert=f"{a['cert']}/{a['stages']}" if k!='ids' else 'N/A'
 lines.append(f"|{k.upper()}|{a['compiler_s']:.3f}|{a['wall_s']:.3f}|{a['search']:.3f}|{cert}|{a['delta']:+.4f}%|{a['better']} / {30-a['better']-a['worse']} / {a['worse']}|{a['peak']:.1f}|")
lines+=['',f"V7 vs V6 compiler {diff(y['compiler_s'],x['compiler_s']):+.2f}%, wall {diff(y['wall_s'],x['wall_s']):+.2f}%, search {diff(y['search'],x['search']):+.2f}%. V7 compiler vs IDS {diff(y['compiler_s'],ids['compiler_s']):+.2f}%. V7 stopped at root on {y['large']}/{y['stages']} stages. V6 accepted {x['largetakes']} changes on stages over the threshold and certified {x['largecert']} there, of which {x['largeroot']} met the threshold at root. Applied stages can differ between methods. The stage certificate covers the searched candidate. Routing can reject that candidate.",'', '|Input|V6 compiler s|V7 compiler s|V6 movement vs IDS|V7 movement vs IDS|','|---|---:|---:|---:|---:|']
for c,t in res['circuits'].items():
 a,b=t['v6'],t['v7'];lines.append(f"|{c}|{a['compiler_s']:.3f}|{b['compiler_s']:.3f}|{a['delta']:+.3f}%|{b['delta']:+.3f}%|")
lines+=['','Movement is a proxy. The benchmark cannot establish hardware speedup or broad superiority.']
text='\n'.join(lines)
(root/'results/processed/v7-fresh.md').write_text(text+'\n')
note(text)
