from bench import *
import zipfile
here=Path(__file__).resolve().parent
src=[here/k for k in ('check.py','test_checker.py','verify_bundle.py','README.md')]+[out/k for k in ('audit.csv','audit.jsonl','reference.csv')]+list(out.glob('*_export.csv*'))
src=[p for p in src if p.suffix in ('.md','.py','.csv','.jsonl')]
assert len(src)==41
with zipfile.ZipFile(out/'BS-IDS-V9-verifier.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
 for p in src:z.write(p,p.name)
 z.writestr('SHA256.json',json.dumps({p.name:sha(p) for p in src},indent=2))
 z.writestr('START_HERE.txt','Extract the full directory. Run python3 verify_bundle.py with Python 3.10 or newer. No third-party packages required. Files contain option tables from separate evidence runs. The original compiler project is only required to generate new data. README.md explains the scope and argument.\n')
