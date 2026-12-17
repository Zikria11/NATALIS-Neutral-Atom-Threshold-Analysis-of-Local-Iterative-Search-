"""Seeded post-pilot validation; preserve original pilot files."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
mode=sys.argv[1]
assert mode in ('cert','exact')
common=[
 ('std::mt19937 rng(15122026);','std::mt19937 rng(2026121502);'),
 ('{size_t(2),size_t(4),size_t(6)}','{size_t(4),size_t(6),size_t(8),size_t(12),size_t(16),size_t(20)}'),
 ('rep<3','rep<5'),
 ('k<2','k<3'),
 ('layers,{std::unordered_set<qc::Qubit>{}}','layers,{std::unordered_set<qc::Qubit>{},std::unordered_set<qc::Qubit>{}}'),
]
if mode=='exact':
    s=(root/'experiments/run_exact_pilot.py').read_text()
    common += [("pilot=root/'build/pilot'","pilot=root/'build/validation-exact'"),('exact-pilot.csv','validation-exact.csv')]
else:
    s=(root/'experiments/run_cert_pilot.py').read_text()
    # Apply workload changes to the generated script after its pilot transformations.
    marker="exec(compile(base,"
    assert s.count(marker)==1
    changes=common+[("pilot=root/'build/certpilot'","pilot=root/'build/validation-cert'"),('cert-pilot.csv','validation-cert.csv')]
    s=s.replace(marker,"\nfor a,b in "+repr(changes)+":\n    assert a in base,a\n    base=base.replace(a,b)\n"+marker)
    common=[]
for a,b in common:
    assert a in s,a
    s=s.replace(a,b)
exec(compile(s,str(root/'experiments/run_validation.py'),'exec'),{'__file__':str(root/'experiments/run_validation.py')})
