from run_v8_fresh import *
from statistics import median
res=json.loads((root/'results/processed/v8-fresh.json').read_text())
s=res['overall'];x=s['v7'];y=s['v8'];ids=s['ids'];fixed=s['fixed']
def diff(a,b):return 100*(a/b-1)
def coverage(a):return 100*a['retained']/a['stages']
methods=['ids','v7','fixed','v8']
names=['IDS','V7','Fixed 6 ms','V8']
lines=['## V8 adaptive budget results','120 physically valid compilations of ten new synthetic circuits. The three repeats share inputs. Compiler time excludes process setup. Retained coverage uses the selected placement cost with the stage lower bound. Stage counts can change when placements diverge. Movement sums the square root of the longest displacement per move batch. Lower is better.','', '|Method|Compiler s|Overhead vs IDS|Wall s|Search s|Lookahead s|Retained coverage|Movement vs IDS|Better / same / worse|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for k,label in zip(methods,names):
 a=s[k];cert=f"{a['retained']}/{a['stages']} ({coverage(a):.2f}%)" if k!='ids' else 'N/A'
 lines.append(f"|{label}|{a['compiler_s']:.3f}|{diff(a['compiler_s'],ids['compiler_s']):+.2f}%|{a['wall_s']:.3f}|{a['search']:.3f}|{a['forecast_s']:.3f}|{cert}|{a['delta']:+.4f}%|{a['better']} / {30-a['better']-a['worse']} / {a['worse']}|")
lines+=['',f"V8 vs V7 compiler {diff(y['compiler_s'],x['compiler_s']):+.2f}%, search {diff(y['search'],x['search']):+.2f}%, retained coverage {coverage(y)-coverage(x):+.2f} percentage points. V8 extended {y['mid']+y['long']} stages beyond 3 ms, including {y['long']} to 25 ms. First improvements by 3ms on {y['early']} of {y['forecasts']} proposed changes, {y['taken']} proposals accepted. Checkpoints measure elapsed time at expansion boundaries, not hard real-time guarantees.",'', '|Input|V8 compiler vs IDS|V7 movement vs IDS|Fixed movement vs IDS|V8 movement vs IDS|','|---|---:|---:|---:|---:|']
for c,t in res['circuits'].items():
 lines.append(f"|{c}|{diff(t['v8']['compiler_s'],t['ids']['compiler_s']):+.2f}%|{t['v7']['delta']:+.3f}%|{t['fixed']['delta']:+.3f}%|{t['v8']['delta']:+.3f}%|")
metric='sum_sqrt_batch_max_distance'
for rep in (1,2,3):
 def total(k,m):return sum(z[m] for z in res['data'] if z['rep']==rep and z['method']==k)
 lines.append(f"\nRepeat {rep} V8 overhead {diff(total('v8','compiler_s'),total('ids','compiler_s')):+.2f}%, movement {diff(total('v8',metric),total('ids',metric)):+.4f}% vs IDS.")
lines+=['','The fixed control and V8 have different total search times. Hardware execution time and broad superiority remain untested.']
text='\n'.join(lines)
(root/'results/processed/v8-fresh.md').write_text(text+'\n')
note(text)
