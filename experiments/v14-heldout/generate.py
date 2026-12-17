from pathlib import Path
from qiskit import QuantumCircuit,transpile,qasm2
from qiskit.synthesis import synth_qft_full
import mqt.bench as bench
import random,hashlib,json
root=Path(__file__).resolve().parents[2];out=root/'benchmarks/v14-fresh'
rng=random.Random(1612202722)
old={hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'benchmarks').glob('*/*.qasm') if p.parent!=out}
spec=[('matching',32,0),('graph',64,0),('qaoa',44,0),('vqe_two_local',44,0),('vqe_two_local',64,0),('qft',112,12)]
manifest=[]
for family,n,width in spec:
 name=f'{family}-{n}'+(f'-bw{width}' if width else '')
 if family=='qft':c=synth_qft_full(n,do_swaps=False,approximation_degree=n-width-1)
 elif family=='matching':
  c=QuantumCircuit(n);c.h(range(n))
  for layer in range(12):
   order=list(range(n));rng.shuffle(order)
   for a,b in zip(order[::2],order[1::2]):c.cz(a,b)
 elif family=='graph':
  c=QuantumCircuit(n);c.h(range(n))
  for a,b in rng.sample([(i,j) for i in range(n) for j in range(i+1,n)],2*n):c.cz(a,b)
 else:
  random.seed(1612202722)
  c=bench.get_benchmark(benchmark=family,level=bench.BenchmarkLevel.ALG,circuit_size=n)
 c.remove_final_measurements(inplace=True)
 c=transpile(c,basis_gates=['u','cz'],optimization_level=2,seed_transpiler=29,num_processes=1)
 native=QuantumCircuit(n)
 for inst in c.data:
  q=[c.find_bit(x).index for x in inst.qubits];op=inst.operation
  if op.name=='u':
   theta,phi,lam=map(float,op.params)
   if lam:native.rz(lam,q[0])
   if theta:native.ry(theta,q[0])
   if phi:native.rz(phi,q[0])
  elif op.name=='cz':native.cz(*q)
  elif op.name=='barrier':native.barrier(*q)
  else:raise ValueError(op.name)
 p=out/(name+'.qasm')
 with p.open('x') as f:f.write(qasm2.dumps(native)+'\n')
 h=hashlib.sha256(p.read_bytes()).hexdigest();assert h not in old;old.add(h)
 manifest.append(dict(name=name,qubits=n,width=width,sha256=h,cz=native.count_ops().get('cz',0),family=family))
 print(manifest[-1],flush=True)
(out/'manifest.json').write_text(json.dumps(manifest,indent=2))
