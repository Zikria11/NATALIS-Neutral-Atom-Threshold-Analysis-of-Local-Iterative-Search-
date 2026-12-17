from pathlib import Path
import json,hashlib,random,traceback,math
import mqt.bench as bench
from qiskit import QuantumCircuit,transpile,qasm2
from qiskit.synthesis import synth_qft_full
from importlib.metadata import version
root=Path(__file__).resolve().parents[1]
out=root/'benchmarks/ids-paper';out.mkdir(exist_ok=True)
# Table 1: number of native two-qubit gates, layers, max parallel gates.
families={
'graphstate':[(60,60,6,22),(80,80,6,30),(100,100,10,34),(120,120,6,43),(140,140,9,48),(160,160,6,59),(200,200,7,77),(500,500,6,184),(1000,1000,7,306),(2000,2000,9,306),(5000,5000,18,306)],
'wstate':[(500,998,501,2),(1000,1998,1001,2)],
'vqe_two_local':[(50,3675,197,25),(100,14850,397,50),(150,33525,597,75),(200,59700,797,100)],
'qaoa':[(50,2348,248,16),(100,9736,508,31),(150,22256,762,47),(200,39552,1028,61)],
'qft':[(500,18620,1994,10),(1000,37620,3994,10)],
'qpeexact':[(500,19579,2987,10),(1000,39579,5987,10)]}
architecture=dict(name='IDS-paper-reconstructed',storage_zones=[dict(zone_id=0,slms=[dict(id=0,site_separation=[4,4],r=73,c=101,location=[0,0])],offset=[0,0],dimension=[400,288])],entanglement_zones=[dict(zone_id=0,slms=[dict(id=1,site_separation=[12,10],r=10,c=34,location=[1,309]),dict(id=2,site_separation=[12,10],r=10,c=34,location=[3,309])],offset=[1,309],dimension=[398,90])],aods=[dict(id=0,site_separation=2,r=101,c=101)],rydberg_range=[[[1,309],[399,399]]])
(out/'architecture.json').write_text(json.dumps(architecture,indent=2)+'\n')
rows=[]
for family,entries in families.items():
 for n,targetg,targetl,targetm in entries:
  name=f'{family}-{n}'
  try:
   random.seed(10)
   if family=='qft':
    # Table gate counts imply 19 retained phase-interaction distances and no final swaps.
    # This is an explicitly inferred approximation, not an author-provided input.
    circ=synth_qft_full(n,do_swaps=False,approximation_degree=n-20)
    prep='Qiskit QFT approximation inferred from Table 1; bandwidth 19, output reversal omitted'
   elif family=='qpeexact':
    # Reconstruct MQT Bench 2.1.0 phase prefix with its seed and truncate the inverse QFT.
    from fractions import Fraction
    rng=random.Random(10);k=n-1;theta=0
    while theta==0:theta=rng.getrandbits(k)
    lam=sum((Fraction(1,1<<i) for i in range(k) if theta&(1<<(k-i-1))),Fraction(0))
    circ=QuantumCircuit(n);circ.x(k);circ.h(range(k))
    for i in range(k):
     angle=(lam*(1<<i))%2
     if angle>1:angle-=2
     if angle:circ.cp(float(angle)*math.pi,k,i)
    circ.compose(synth_qft_full(k,do_swaps=False,inverse=True,approximation_degree=k-20),qubits=list(range(k)),inplace=True)
    prep='MQT Bench 2.1.0 phase prefix seed 10, inferred inverse QFT bandwidth 19, swaps omitted'
   else:
    circ=bench.get_benchmark(benchmark=family,level=bench.BenchmarkLevel.ALG,circuit_size=n)
    prep='MQT Bench 2.1.0 ALG; Python random.seed(10) for graph generation'
   circ.remove_final_measurements(inplace=True)
   # Compiler supports only unitary native operations; global barrier is safe but avoid barriers
   # from terminal measurement removal only; retain other barriers if present.
   circ=transpile(circ,basis_gates=['u','cz'],optimization_level=2,seed_transpiler=10,num_processes=1)
   assert not circ.parameters
   # Translate general single-qubit U into RZ-RY-RZ, preserving the unitary up to global phase.
   native=QuantumCircuit(n)
   for inst in circ.data:
    q=[circ.find_bit(x).index for x in inst.qubits];op=inst.operation
    if op.name=='u':
     theta,phi,lam=map(float,op.params)
     if lam!=0:native.rz(lam,q[0])
     if theta!=0:native.ry(theta,q[0])
     if phi!=0:native.rz(phi,q[0])
    elif op.name=='cz':native.cz(*q)
    elif op.name=='barrier':native.barrier(*q)
    else:raise ValueError(op.name)
   circ=native
   assert set(circ.count_ops())<= {'rz','ry','cz','barrier'},circ.count_ops()
   path=out/(name+'.qasm');path.write_text(qasm2.dumps(circ)+'\n')
   # Match upstream ASAP scheduler's CZ-layer placement including its 306-capacity rule.
   nextlayer=[0]*n;layers=[]
   for inst in circ.data:
    if inst.operation.name=='barrier':
     nextlayer=[len(layers)]*n
    elif inst.operation.name=='cz':
     a,b=[circ.find_bit(q).index for q in inst.qubits];k=max(nextlayer[a],nextlayer[b])
     while k<len(layers) and layers[k]>=306:k+=1
     if k==len(layers):layers.append(0)
     assert k<len(layers)
     layers[k]+=1;nextlayer[a]=nextlayer[b]=k+1
   assert circ.num_qubits==n
   g=sum(layers);row=dict(name=name,qubits=n,family=family,paper_cz=targetg,paper_layers=targetl,paper_parallel=targetm,cz=g,layers=len(layers),max_parallel=max(layers,default=0),gate_count_match=g==targetg,all_structure_match=(g,len(layers),max(layers,default=0))==(targetg,targetl,targetm),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),preprocessing=prep,status='ready')
  except Exception as e:
   row=dict(name=name,qubits=n,family=family,status='failed',error=repr(e));traceback.print_exc()
  rows.append(row)
  (out/'manifest.json').write_text(json.dumps(dict(mqt_bench=version('mqt.bench'),qiskit=version('qiskit'),seed=10,circuits=rows),indent=2)+'\n')
  print(row,flush=True)
print('Generation complete',flush=True)
