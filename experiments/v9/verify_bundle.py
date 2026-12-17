from pathlib import Path
import csv,json,hashlib
from collections import Counter
from check import check
from test_checker import tests
def verify(p):
 for name,digest in json.loads((p/'SHA256.json').read_text()).items():
  assert hashlib.sha256((p/name).read_bytes()).hexdigest()==digest,name
 tests(p);check(p/'audit.jsonl')
 counts=Counter()
 for f in sorted(p.glob('*_export.csv.jsonl')):
  check(f)
  with f.with_suffix('').open() as a:counts.update(x['status'] for x in csv.DictReader(a))
 assert len(list(p.glob('*_export.csv.jsonl')))==17
 print('Verified 17 exports. Open rows carry no claim.',dict(counts))
if __name__=='__main__':verify(Path(__file__).resolve().parent)
