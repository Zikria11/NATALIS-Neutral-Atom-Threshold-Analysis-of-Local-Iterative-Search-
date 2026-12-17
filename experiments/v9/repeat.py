from bench import *
if __name__=='__main__':
 mode='repeat'
 plan=json.loads((out/'standard-plan.json').read_text())
 assert sha(exe)==plan['binary']
 cs=list(plan['inputs']);rr=random.Random(1612202663);tasks=[]
 for rep in (2,3):
  order=cs.copy();rr.shuffle(order)
  for c in order:
   block=[(c,rep,m,(cs.index(c)+rep)%2) for m in ('v9','plain','ids')]
   rr.shuffle(block);tasks+=block
 plan['tasks']=tasks
 with (out/'repeat-plan.json').open('x') as f:json.dump(plan,f,indent=2)
 with ProcessPoolExecutor(1) as a,ProcessPoolExecutor(1) as b:
  count=0
  for rep in (2,3):
   for f in as_completed([(a,b)[t[-1]].submit(run,t) for t in tasks if t[1]==rep]):
    z=f.result();count+=1
    with (out/'repeat.jsonl').open('a') as log:log.write(json.dumps(z)+'\n')
    print(count,z['tag'],z['exit'],z['report'].get('valid'),flush=True)
