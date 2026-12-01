# STATUS — laboratorio Chema / JM
Actualizado: 01/12/2026. Rama feat/jm-r2-private-media-20261130.

## P0 reabierto — fuentes legacy ausentes
- Público aún **017de1e / cac3f6e / f15ff91** mientras termina el cierre Owner seguro.
- Brave real: draft **409 private_media_missing**, Back to footage abre los seis vídeos/máster registrados.
- La sesión visible corresponde a otro concierto existente distinto del workspace de referencia; Owners separados.
- Recuperados **7 medios / 197.763.436 bytes**, con SHA/readback R2 verificable.
- Tres proxies exactos; tres regenerados desde originales identificados por huella; máster contrastado con audio de preview guardado (correlación 0,975).
- Backup de metadatos previo; **50 JSON de edición idénticos**, salvo actualización veraz del registro de fuentes.
- No reimportación, nuevo proyecto, nuevo montaje ni render completo.

## Candidato preparado, aceptación completa pendiente
- Montara **4442fdc**, Engine **5e8e4f3**, Mixer **f15ff91**, bundle inmutable verificado.
- Fuentes primarias ausentes sin respaldo bloquean checkpoint antes de cualquier evicción.
- Hidratación incluye claves de diccionario; conserva Owner/workspace/generación, symlinks y SHA.
- Reapertura restaura rango/duración/formato/cámaras reales; Continue sin cambios conserva el plan.
- Engine permite regenerar previews tras export fallido, manteniendo visible el error y rechazando tareas activas.
- RED R2 2 FAIL/17 PASS → GREEN **19/19**; Engine preview RED 409 → GREEN 200 con FFmpeg real.
- Mac: **50 PASS +22 subtests**, Node **7 PASS**, Engine **17 PASS**.
- Linux final: **85 PASS +52 subtests**, Engine **17 PASS**, launcher real aislado PASS.
- El cierre anterior está archivando numerosas cachés legacy; sin parada forzada ni edición del ledger.
- Verificación pendiente Brave: Continue → cámaras/POV → editor → play/audio → guardar/cerrar/reabrir.
- No certificar el P0 por Continue=200; recuperar MP4 anterior sólo del mismo proyecto si existe.

## Protección y continuación
- Rollback R2 compatible **017de1e/cac3f6e** retenido; no usar versión sin recuperación R2.
- MAIN/FER/Companion/staging236/Core415 sin cambios; no nuevas credenciales ni servicios.
- Informe: JM_MISSING_MEDIA_REOPENED_20261201.md.
- Próximo punto: terminar checkpoint confirmado, backup consistente, activar sólo portal/broker JM y completar aceptación pública.
