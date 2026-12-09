"""Append a concise revision note without replacing the user's local RFC or bitácora."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MARK='## Revisión de presentación — 8 dic 2026'
NOTE='''

## Revisión de presentación — 8 dic 2026

Se conserva el diseño de 14 tablas, 8 consultas SQL, 12 pruebas y el escenario private. El fixture actualizado tiene 72 productos, 504 filas por fotografía, 3,457 eventos iniciales; demo: 15 mensajes, 14 ventas nuevas, 7 cambios de departamento. El nuevo dashboard presenta un resumen más 8 páginas Q01–Q08. El perfil reproducible está en `config/simulation.json`; no regenerar sobre volúmenes fixture anteriores. La configuración del transporte Kafka expone tamaño de lote y linger. Las cifras fixture y número de páginas de secciones históricas anteriores quedan sustituidas por estos valores. Revisar [documentación y demostración](docs/MEJORAS_PRESENTACION.md) y [esquema completo](docs/esquema_postgresql.svg). Resultados de integración de esta revisión pendientes de ejecución en WSL; certificaciones previas corresponden a la versión anterior.
'''
for name in ['README.md','RFC.md','BITACORA.md']:
    p=ROOT/name;s=p.read_text(encoding='utf-8')
    if MARK not in s:p.write_text(s.rstrip()+NOTE+'\n',encoding='utf-8')
    print('PASS:',name)
