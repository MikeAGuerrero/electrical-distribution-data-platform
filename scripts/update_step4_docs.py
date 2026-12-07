"""Append Step 4 notes once, preserving local edits and Kafka correction."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MARK='<!-- step4-transformation -->'
for name,fragment in [('BITACORA.md','step4_bitacora.md'),('RFC.md','step4_rfc.md'),('README.md','step4_readme.md')]:
    p=ROOT/name
    if not p.exists(): raise FileNotFoundError(name)
    if MARK not in p.read_text(encoding='utf-8'):
        with p.open('a',encoding='utf-8') as f:
            f.write('\n\n'+MARK+'\n'+(ROOT/'docs'/fragment).read_text(encoding='utf-8')+'\n')
        print('Updated',name)
    else: print('Already updated',name)
