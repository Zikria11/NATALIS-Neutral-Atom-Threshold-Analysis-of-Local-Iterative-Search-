from run_v5_holdout import *
d=json.loads((root/'results/processed/v5-holdout.json').read_text())
a=d['applied'];dr=d['diagnostic']
def delta(k,m):return 100*(a[k][m]/a['ids'][m]-1)
lines=['## V5 cache on fresh circuits','All 90 compiler runs passed physical validation. Three repeats per circuit measure timing variability on six distinct synthetic inputs. The diagnostic runs reproduced native IDS traces byte for byte. Stage type, job count and IDS cost matched across diagnostics and repeats. The 5% certificate concerns the stage objective. Applied runs can change later placements. Movement proxy = sum of square roots of maximum atom travel per movement batch. It is not calibrated hardware execution time.','|Method|Certified stage observations|Median gap|Child evaluations|Compiler seconds|Atom moves|Movement proxy vs IDS|Peak MiB|','|---|---:|---:|---:|---:|---:|---:|---:|']
for k in bins:
 x=dr.get(k);t=a[k]
 diag=f"{x['cert']}/{x['n']}|{x['median_gap']:.2f}%|{x['evaluated']}" if x else 'N/A|N/A|N/A'
 lines.append(f"|{k.upper()}|{diag}|{t['compiler_s']:.3f}|{t['atom_moves']}|{delta(k,'sum_sqrt_batch_max_distance'):+.3f}%|{t['peak_mib']:.1f}|")
lines+=['','Compiler times are totals over 18 compilations per method, excluding setup and diagnostics. Two workers shared the CPU package.','|Circuit|V4 certified|V5 certified|V5 movement proxy vs IDS|','|---|---:|---:|---:|']
for c,v in d['circuits'].items():
 r=v['diagnostic'];t=v['applied'];m='sum_sqrt_batch_max_distance'
 lines.append(f"|{c}|{r['v4']['cert']}/{r['v4']['n']}|{r['v5']['cert']}/{r['v5']['n']}|{100*(t['v5'][m]/t['ids'][m]-1):+.3f}%|")
for k in ['v4','v5']:
 print(k,{m:round(delta(k,m),4) for m in ['compiler_s','wall_s','atom_moves','move_batches','total_atom_distance','sum_sqrt_batch_max_distance']})
for c in d['circuits']:
 vals=[]
 for rep in [1,2,3]:
  z={r['alg']:r for r in d['runs'] if r['c']==c and r['rep']==rep};m='sum_sqrt_batch_max_distance'
  vals.append(round(100*(z['v5'][m]/z['ids'][m]-1),3))
 print(c,vals)
text='\n'.join(lines)
(root/'results/processed/v5-holdout.md').write_text(text+'\n')
print(text)
