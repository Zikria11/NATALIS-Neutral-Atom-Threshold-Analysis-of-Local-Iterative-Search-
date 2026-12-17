from pathlib import Path
import subprocess,time,sys
root=Path(__file__).resolve().parents[1]
# Wait only for the actual launched experiment process, not a guessed time.
pid=437682
while True:
 try:
  cmd=Path(f'/proc/{pid}/cmdline').read_bytes()
  if b'run_adaptive_erasure.py' not in cmd:break
 except FileNotFoundError:break
 time.sleep(3)
subprocess.run([sys.executable,str(root/'experiments/summarize_adaptive_recomparison.py')],check=True)
