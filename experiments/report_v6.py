from run_v6_fresh import *
res=json.loads((root/'results/processed/v6-fresh.json').read_text())
old=json.loads((root/'results/processed/v6-graph24.json').read_text())
s=res['overall'];z=s['v6']
lines=['## V6 lookahead results','90 physically valid compilations. Ten fresh synthetic circuits, three repetitions each, IDS strict routing. Movement is the sum across movement batches of the square root of the longest atom displacement per batch. Lower is better. Reported compiler time excludes process setup. Search uses 50 ms per stage before lookahead.','|Method|Movement vs IDS|Better / equal / worse runs|Compiler s|Atom moves|Move batches|Peak MiB|','|---|---:|---:|---:|---:|---:|---:|']
for k in ['ids','v5','v6']:
 a=s[k];lines.append(f"|{k.upper()}|{a['delta']:+.4f}%|{a['better']} / {30-a['better']-a['worse']} / {a['worse']}|{a['compiler_s']:.3f}|{a['atom_moves']}|{a['move_batches']}|{a['peak']:.2f}|")
lines.extend(['',f"Accepted {z['taken']} of {z['forecasts']} proposals. Lookahead itself consumed {z['forecast_s']:.4f} s. Compiler time changed by {100*(z['compiler_s']/s['v5']['compiler_s']-1):+.2f}% vs V5, {z['compiler_s']/s['ids']['compiler_s']:.2f}x IDS. Repetitions share inputs. Separate methods may explore different placements under time limits.",'','|Circuit|V5 vs IDS|V6 vs IDS|Accepted / proposed|','|---|---:|---:|---:|'])
for c,t in res['circuits'].items():
 lines.append(f"|{c}|{t['v5']['delta']:+.4f}%|{t['v6']['delta']:+.4f}%|{t['v6']['taken']} / {t['v6']['forecasts']}|")
lines+=['','Original graph-24, separate development check. V6 vs IDS in three new runs '+', '.join(f"{x['delta']:+.4f}%" for x in old)+'.','The forecast has no guarantee beyond its window. Native validation checks physical feasibility. Movement estimates are not hardware timing measurements.']
text='\n'.join(lines)
(root/'results/processed/v6-fresh.md').write_text(text+'\n')
note(text)
