from pathlib import Path
import subprocess
d=Path(__file__).resolve().parent;root=d.parents[1];b=root/'build/sota-standard'
s=(root/'build/v14/study.hpp').read_text()
assert s.count('bool relaxed=false){')==1
s=s.replace('bool relaxed=false){','bool relaxed=false,int generic_mode=-1){')
s=s.replace('size_t nodes=0,removed=0;','size_t nodes=0,removed=0,generated=0,peak=0;')
marker='    // Relax one non-next future job;'
assert s.count(marker)==1
s=s.replace(marker,(d/'traversals.inc').read_text()+marker)
s='#include <map>\n'+s
(b/'study.hpp').write_text(s)
subprocess.run(['g++','-std=c++20','-O3','-fno-fast-math','-ffp-contract=off','-I',str(b),str(d/'run.cpp'),'-o',str(b/'run')],check=True)
