"""Finalize README and RFC without replacing the user's RFC link or bitácora notes."""
import argparse,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
START='<!-- step6-final-start -->'; END='<!-- step6-final-end -->'

def section(text,body):
    if START in text:
        return text[:text.index(START)]+START+'\n'+body+'\n'+END+text[text.index(END)+len(END):]
    return text.rstrip()+'\n\n'+START+'\n'+body+'\n'+END+'\n'

def main():
    p=argparse.ArgumentParser();p.add_argument('--finalize',action='store_true');a=p.parse_args()
    logs=ROOT/'logs';logs.mkdir(exist_ok=True)
    certificate='Pendiente de ejecutar desde origin.'
    reconciliation='Pendiente de exportar evidencia local del estado inicial.'
    if a.finalize:
        commit=(logs/'certified_commit.txt').read_text().strip()
        assert re.fullmatch(r'[0-9a-f]{40,64}',commit)
        assert any(f'Certified commit: {commit}' in x.read_text(errors='replace') and 'PASS: clean GitHub clone, reconciliation, rollback/recovery, dashboard and unchanged Gold' in x.read_text(errors='replace') for x in logs.glob('clean_clone_*.log')), 'Missing successful clean-clone evidence'
        subprocess.run(['git','merge-base','--is-ancestor',commit,'HEAD'],cwd=ROOT,check=True)
        assert any((logs/f'evidencia_{m}_initial.md').exists() for m in ('private','fixture')), 'Run collect_evidence.py first'
        certificate=f'PASS en clon de origin, commit `{commit}` (fixture).'
        reconciliation='PASS en fixture por fecha/sucursal/tipo/procedencia y en evidencia inicial local.'
    rfc=ROOT/'RFC.md'; text=rfc.read_text(encoding='utf-8')
    text=re.sub(r'^\*\*Estado:\*\*.*$', '**Estado:** implementación académica funcional; '+('certificación final ejecutada.' if a.finalize else 'Pasos 1–5 aprobados por el autor; cierre pendiente de certificación desde origin.'),text,count=1,flags=re.M)
    # Only edit the obtained column of the original Metrics table, preserving other content.
    results={
      'Flujo reproducible':certificate,
      'Capas':'PASS en WSL según confirmación del autor: 3 esquemas de datos y 1 de control, 14 tablas.',
      'Incrementalidad':'PASS en WSL, ensayo fixture: 15 mensajes nuevos; 14 ventas únicas.',
      'Idempotencia':'PASS en WSL: segunda corrida sin nuevos registros; huellas Gold iguales.',
      'Calidad':'PASS en WSL: 12 pruebas SQL; 0 filas malas en estado certificado.',
      'Conciliación':reconciliation,
      'Historia':'PASS en ensayo fixture: dos cortes, 7 cambios de departamento conservados.',
      'Recuperación':('PASS en clon fixture: fallo antes de commit, Gold y checkpoints intactos, recuperación posterior.' if a.finalize else 'Implementada; prueba de fallo controlado pendiente en clon fixture.'),
      'Observabilidad':'PASS en WSL: log de etapas de ingesta y transformación, tiempos y conteos.',
      'Preguntas de negocio':'PASS en WSL: 8 consultas y 4 páginas AppTest. La interpretación ejecutiva se prepara con evidencia local.'}
    for name,value in results.items():
        pattern=r'^(\| '+re.escape(name)+r' \|[^\n|]*\|[^\n|]*\|)[^\n|]*\|$'
        text,n=re.subn(pattern,lambda m:m[1]+' '+value+' |',text,count=1,flags=re.M)
        if not n: print('Review manually: Metrics row',name)
    summary='''## Cierre de implementación — Paso 6

Este apartado y la columna Obtenido de §10 describen el estado final y prevalecen sobre las anotaciones de planificación de §§5–7 y anexos cronológicos que dicen «pendiente». Los Pasos 1–5 fueron ejecutados y aprobados por el autor en WSL. Las cifras de preparación son conteos de manifiesto; las pruebas de ejecución fueron confirmadas por el autor, no observadas directamente en el entorno de generación de documentos.

**Arquitectura realizada:** cinco servicios Compose (postgres, kafka, kafka-init, runner, dashboard); PostgreSQL 18, Kafka 4.0.0 KRaft, Python/uv; 14 tablas (3 Bronze, 3 Silver, 5 Gold, 3 Control); ocho transformaciones, doce pruebas SQL, ocho consultas y cuatro páginas Streamlit. El directorio de Kafka definitivo es `/var/lib/kafka/data`. El código Python operativo está en `scripts/` (no `src/` como se contempló inicialmente). El catálogo fijo de sucursales se registra en metadatos de control. La publicación de Silver/Gold es atómica, el dashboard usa Gold y consulta control para estado. No se requiere OLTP, cloud ni nuevas dimensiones.

**Trazabilidad de cambios:** Paso 1: limpieza y costo estimado, folio/SKU, fixtures deterministas y fotos completas. Paso 2: tipos, restricciones, puertos, corrección de ruta Kafka. Paso 3: checkpoints de archivos, productor, consumidor y vínculo de modo; entrega al menos una vez con deduplicación. Paso 4: índices, rollback, reglas ABC y recencia. Paso 5: cuatro páginas, runner automático, fixture aislado. Paso 6: conciliación exacta de fuentes preparadas contra Gold, ensayo controlado de rollback, clon remoto independiente y documentación ejecutiva. Ver BITACORA.md y anexos anteriores para motivos y limitaciones.

**Resultados técnicos:** escenario privado inicial 4,220 productos, 7 sucursales, 218,892 ventas y 29,540 filas de inventario (conteos de manifiesto y verificaciones aprobadas). Fixture inicial 24 productos, 1,348 ventas y 168 inventarios. Ensayo fixture: 1,363 mensajes Bronze, 1,362 ventas Gold y 336 inventarios; al repetir, Gold permanece igual. Demo privada reservada: valores previstos 218,907 mensajes, 218,906 ventas y 59,080 inventarios. No se declara ejecutada la demo privada antes de la exposición.

**Certificación desde remoto:** '''+certificate+'\n\n**Conciliación:** '+reconciliation+'''

Los resultados monetarios se extraen de `logs/evidencia_<modo>_initial.md`, no se versionan cuando son privados. Las seis sucursales sintéticas no representan desempeño comercial real; Hermosillo histórico preparado tampoco es un informe contable oficial. La exposición debe identificar procedencia y autorización de uso. No hay garantía de exactly-once entre sistemas, alta disponibilidad ni reconstrucción histórica fuera de las fotografías. La fecha de corte de simulación no es la fecha de ejecución.
'''
    rfc.write_text(section(text,summary),encoding='utf-8')
    bit=ROOT/'BITACORA.md'; bit.write_text(section(bit.read_text(encoding='utf-8'),'''## Registro 06 — Cierre y defensa

Se preserva la documentación cronológica y las anotaciones locales. `README.md` se reorganiza para que un evaluador arranque desde el repositorio sin recorrer seis paquetes. `collect_evidence.py` verifica hashes, concilia conteos e importes preparados con Gold agrupados por fecha/sucursal/tipo/origen (inventarios por sucursal/origen), ejecuta 12 pruebas y obtiene los ocho indicadores en una transacción de solo lectura. El informe queda en logs/ ignorado por Git.

`certify_clean_clone.sh` clona origin en directorio temporal, usa un proyecto Compose y puertos independientes, verifica el estado inicial, dashboard y conciliación; publica demo solo en fixture, fuerza fallo antes del commit de Silver/Gold y compara huellas y checkpoints de transformación; reintenta, valida 14 ventas nuevas y repite para demostrar idempotencia. La ingesta de Bronze sí permanece tras el rollback: esa es la razón por la que puede recuperarse. No borrar volúmenes privados. Los logs de fallo sobreviven porque la auditoría se realiza con conexión independiente.

Estado del clon: '''+certificate+'''

La guía de estudio y el guion de exposición explican el sistema sin exigir memorizar código. El paquete no cambia reglas de negocio ni servicios; añade comprobaciones y documentación. La revisión de confidencialidad y autorización de exhibición siguen a cargo del autor.'''),encoding='utf-8')
    readme=ROOT/'README.md'; backup=logs/'README_antes_paso6.md'
    if not backup.exists():backup.write_text(readme.read_text(encoding='utf-8'),encoding='utf-8')
    readme.write_text((ROOT/'docs/README_FINAL.md').read_text(encoding='utf-8'),encoding='utf-8')
    print('PASS: final README, RFC and BITACORA updated; prior README backed up in logs/')
if __name__=='__main__':main()
