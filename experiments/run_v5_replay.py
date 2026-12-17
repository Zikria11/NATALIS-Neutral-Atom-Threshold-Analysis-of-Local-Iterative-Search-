from run_v5_holdout import *
work=root/'results/v5-replay';binary=root/'build/v5-replay/paper'
def specs(rep,kind):
 a=read(dest/f'graph-24-{rep}-v5-{kind}.csv')
 return [(str(i),dict(ids=float(r['ids_cost']),cost=float(r['upper']),stage=r['stage'])) for i,r in enumerate(a) if float(r['upper'])<float(r['ids_cost'])]
def trial(items):
 key=json.dumps(dict(items),sort_keys=True)
 tag=hashlib.sha256(key.encode()).hexdigest()[:12]
 p=work/(tag+'.csv');cfg=work/(tag+'.target');trace=Path(str(p)+'.naviz')
 if not cfg.exists():
  cfg.write_text(key)
  with (work/(tag+'.log')).open('w') as f:
   subprocess.run(['timeout','60s',str(binary),str(p),str(arch),str(inp/'graph-24.qasm'),'8','500',str(cfg)],cwd=build,stdout=f,stderr=f)
 assert cfg.read_text()==key
 info=json.loads(Path(str(p)+'.json').read_text())
 if not info.get('valid'):print('failed',tag,info.get('error'),key,flush=True);return None
 assert len(read(p))==len(items)
 print(tag,list(dict(items)),sha(trace)[:12],flush=True)
 return tag
if __name__=='__main__':
 assert os.access(binary,os.X_OK)
 note('## Graph-24 replay\nHistorical runs stored local costs and traces but no option IDs. Reconstruct improved placements at recorded costs (500ms search cap), validate original IDS cost at each targeted row, log option chains and verify full trace hashes. Use IDS for all other decisions. Compare each applied prefix to previous; also test individual improvements discovered on the fixed diagnostic path. This is attribution, not a timing benchmark. Row numbers zero-based.')
 plan={'baseline':trial([]),'prefix':{},'single':[]}
 for rep in [1,2,3]:
  a=specs(rep,'apply');plan['prefix'][rep]=[trial(a[:i]) for i in range(1,len(a)+1)]
  last=plan['prefix'][rep][-1]
  if last:print('trace match',rep,sha(work/(last+'.csv.naviz'))==sha(dest/f'graph-24-{rep}-v5-apply.csv.naviz'),flush=True)
 for rep in [1,2,3]:
  for item in specs(rep,'diagnostic'):
   t=trial([item])
   if t not in plan['single']:plan['single'].append(t)
 (work/'plan.json').write_text(json.dumps(plan,indent=2))
