from pathlib import Path
import shlex,subprocess
root=Path(__file__).resolve().parents[1]
build=root/'build/baseline'
commands=subprocess.check_output(['ninja','-t','commands','mqt-qmap-na-zoned-test'],cwd=build,text=True).splitlines()
args=shlex.split(next(x for x in commands if ' -c ' in x and x.endswith('/HeuristicPlacer.cpp') and ' -o ' in x))
flags=[a for a in args[1:] if a.startswith(('-I','-D','-std=','-m','-O','-g','-flto','-fno-fat-lto')) and not a.startswith('-DTEST_CIRCUITS')]
link_args=shlex.split(next(x for x in commands if ' -o test/na/zoned/mqt-qmap-na-zoned-test ' in x).split(' && ')[1])
libs=link_args[link_args.index('-o')+2:]
for variant,source in [('baseline','validation-restored'),('erasure','erasure')]:
    p=root/'build'/('heldout-'+variant);p.mkdir(exist_ok=True)
    s=(root/'build'/source/'cert_pilot.cpp').read_text()
    s=s.replace('int main(int argc,char** argv){','int main(int argc,char** argv){').replace('if(argc!=2)return 2;','if(argc!=3)return 2;')
    s=s.replace('auto arch=na::zoned::Architecture::fromJSONString(R"(', 'std::string architecture=R"(')
    s=s.replace('})");','})";',1) if False else s
    # Only change the raw architecture literal in main.
    start=s.index('std::string architecture=R"(')
    end=s.index('})");',start)
    s=s[:end]+s[end:].replace('})");','})";',1)
    end=s.index('  auto cfg=',start)
    s=s[:end]+'''  if(std::string(argv[2])=="wide"){
    auto replace=[&](std::string a,std::string b){auto pos=architecture.find(a);if(pos==std::string::npos)throw std::runtime_error("architecture substitution");architecture.replace(pos,a.size(),b);};
    replace("[3, 3]","[4, 4]");
    replace("[60, 60]","[80, 80]");
    replace("[5, 70]","[5, 100]");
    replace("[7, 70]","[7, 100]");
    replace("[5, 70]","[5, 100]");
    replace("[5, 70]","[5, 100]");
    replace("[55, 110]","[65, 150]");
    replace("[50, 40]","[60, 50]");
  }
  auto arch=na::zoned::Architecture::fromJSONString(architecture);
'''+s[end:]
    s=s.replace('std::mt19937 rng(2026121502);','std::mt19937 rng(2026121519);').replace('{size_t(4),size_t(6),size_t(8),size_t(12),size_t(16),size_t(20)}','{size_t(6),size_t(10),size_t(14),size_t(18),size_t(24)}').replace('rep<5','rep<4').replace('k<3','k<3')
    # Keep strong-bound budget comparisons only.
    s=s.replace('for(bool useStrong:{false,true})','for(bool useStrong:{true})')
    cpp=p/'cert_pilot.cpp';cpp.write_text(s);obj=p/'cert_pilot.o';exe=p/'cert_pilot'
    print('Compiling',variant,flush=True)
    subprocess.run([args[0],*flags,'-c',str(cpp),'-o',str(obj)],cwd=build,check=True)
    subprocess.run([link_args[0],'-O3','-flto=auto',str(obj),'-o',str(exe),*libs],cwd=build,check=True)
for arch in ('original','wide'):
    for v in ('baseline','erasure'):
        print('Running',arch,v,flush=True)
        subprocess.run([str(root/'build'/('heldout-'+v)/'cert_pilot'),str(root/'results'/f'heldout-{arch}-{v}.csv'),arch],cwd=build,check=True)
print('Heldout suite complete',flush=True)
