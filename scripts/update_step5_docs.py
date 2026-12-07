"""Append Step 5 notes once, preserving local edits and Kafka correction."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MARK='<!-- step5-dashboard -->'
for name,fragment in [('BITACORA.md','step5_bitacora.md'),('RFC.md','step5_rfc.md'),('README.md','step5_readme.md')]:
    p=ROOT/name
    if not p.exists(): raise FileNotFoundError(name)
    if MARK not in p.read_text(encoding='utf-8'):
        with p.open('a',encoding='utf-8') as f:
            f.write('\n\n'+MARK+'\n'+(ROOT/'docs'/fragment).read_text(encoding='utf-8')+'\n')
        print('Updated',name)
    else: print('Already updated',name)
