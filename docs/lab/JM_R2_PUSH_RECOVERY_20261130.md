# JM R2 — recuperación fría de Push

30/11/2026. Base **106e679 + b121e95**, rama `feat/jm-r2-private-media-20261130`. Exclusivamente aceptación aislada, sin activar público.

## Diferencias exactas del diagnóstico anterior
Se reutilizó el par privado `push-review-before.json` / `push-review-after.json` guardado. Había **22 diferencias**, todas en identidad/disponibilidad de caché, no en las tomas de la revisión:

| Campo JSON | Índices de toma | Cambio observado |
|---|---|---|
| `items[].thumbnail_asset` | 0–4 | Cambia el hash del JPEG |
| `items[].preview` | 0–4 | Cambia el identificador `?v=` |
| `items[].preview_ready` | 1–4 | true → false |
| `items[].thumbnail` | 1–4 | URL existente → null |
| `items[].thumbnail_status` | 1–4 | ready → missing |

No cambiaron en ese par camera_id, source, duration_sec, master_start_sec, pose, transition_type ni demás campos. Esto **no certificaba por sí solo** toda la edición, porque review no expone íntegro el plan y los captions son otra respuesta.

## Causa y corrección
`core.shot_review._thumbnail_asset` incluye la fecha nanosegundo de la fuente en la clave. `core.review_previews.preview_path` incluye la misma fecha y la del audio maestro. R2 conservaba bytes/SHA y nombres, pero la descarga creaba nuevos archivos con mtime actual: el Engine calculaba claves distintas y no encontraba los previews ya archivados.

El adaptador ahora conserva **mtime_ns** en el catálogo privado existente, tanto en el archivado de un medio como en el checkpoint completo; tras recuperar y verificar los bytes aplica esa fecha exacta con `os.utime(..., follow_symlinks=False)`. No se cambia Engine, claves de caché, datos del montaje ni rutas de autenticación. Se conserva la comprobación de SHA y de archivo estable durante archivado. Timestamp opcional validado como entero acotado, rechazando bool/corrupción.

Compatibilidad: entradas antiguas sin timestamp siguen siendo legibles. No se inventa una fecha original que nunca se registró; esas entradas pueden necesitar regenerar caché. Las entradas nuevas y los checkpoints capturan la marca verificable actual. No fallback al almacenamiento permanente de VM.

## Prueba reforzada sin excluir diferencias
Driver real existente `--push-only`, mismas muestras TuneUp, aplicación 99db0ed con adaptador candidato, Engine **e8d50a4**, Mixer **f15ff91**. Owner SessionStore de aceptación y worker systemd con PrivateNetwork/DynamicUser; no nueva sesión Google ni prueba visual Brave.

Antes/después se guardan y comparan:
- **review completo**, incluyendo los 22 campos que antes cambiaban; no se filtran ni normalizan;
- **timeline completo y revisión hash del plan**, para todas las tomas/duraciones/cámaras y contenido del plan;
- **shot completo de la toma editada**, incluyendo framing/zoom/pose/movimiento;
- **inputs, settings y stages completos** del proyecto, incluyendo fuentes de audio/sync y exportación;
- **compose completo**, con captions, tiempos, estilo y overlays;
- **SHA del MP4 descargado**, y contador de operaciones render/compose inalterado tras reabrir.

Cierre reconocido por broker → checkpoint con lectura SHA de R2 → prueba de cero medios locales → nueva generación → apertura del proyecto → descarga del resultado existente. El driver guarda pruebas de cierre. Después decodifica vídeo/audio completos.

El límite de respuesta del canal sigue en 38 s. Un ensayo lo agotó mientras R2 seguía archivando: el driver consulta entonces `status_owner` autenticado hasta off (el broker sólo confirma stopped tras archivo/evicción y cgroup vacío). No presume cierre por desconexión ni repite una parada destructiva. Sigue exigiendo el snapshot independiente con cero medios. La limpieza del harness espera a sus tareas antes de retirar objetos QA; no cambia servicios públicos.

## Resultado de la ejecución final
**PASS real por API Linux.** Se conserva estrictamente el JSON completo de review (cero diferencias), timeline y su revisión completa, shot editado, inputs/settings/stages y compose. Se verifican cortes/duraciones/cámaras, framing/zoom/movimiento, captions/tiempos, audio/sync y configuración de exportación.

El resultado descargado tras nueva generación coincide por SHA con el descargado antes de cerrar; contador render/compose sin cambios durante recuperación. FFprobe y decodificación completa de streams PASS (`all_outputs_decode=true`). No se repitió el render después de reabrir.

**29 archivos / 100.648.281 bytes registrados**, **0 medios locales restantes** en los dos cierres confirmados. Es el mismo lote recuperado y retirado otra vez, no dos lotes de ahorro distintos. La confirmación final llegó por close_owner normal; la rama de polling tras timeout no fue necesaria en la ejecución PASS. Objetos R2 propios QA retirados al finalizar; evidencias privadas conservadas.

## Pruebas y límites
- Nuevos tests focales de timestamp: **2 PASS Mac y 2 PASS Linux**, sin skips; se seleccionan sólo estos casos, no se repiten Stage/Music/Mixer/multipart/IPC.
- Pruebas del almacén durante desarrollo: 15 PASS tras corregir un NameError inicial del candidato; ese ensayo falló antes del render y no se cuenta como aceptación.
- `py_compile` y `git diff --check` satisfactorios.
- No render después de la reapertura. El render inicial genera exclusivamente el resultado del proyecto sintético de aceptación.

Público conserva **99db0ed/e8d50a4/f15ff91**. Rollback: candidato no activado; mantener adaptador compatible para cualquier workspace que tenga medios exclusivamente R2. MAIN, FER, Companion y Core415 intactos. Sin nuevos servicios, tokens o recursos.


## Incidencias y continuación
Un primer ensayo del candidato detectó un NameError de inicialización en archive, corregido y repetido antes de la aceptación. Otro ensayo terminó por timeout de la respuesta de cierre mientras seguía archivando R2; no se cuenta como PASS ni se ocultó. La ejecución final concluyó completamente con pruebas independientes de evicción.

Push frío queda resuelto por API. Siguiente fase separada: concurrencia durante transferencia S3 larga y preflight/rollback del candidato completo; aceptación visual antes de activar. No repetir este render ni las pruebas de módulos ya aprobados.

## Artefacto final verificado
- **5 tomas**, **8,000000 s**, H.264 **1080×1920**, AAC **48 kHz estéreo**; **3.516.879 bytes**.
- Toma editada recuperada: framing **x=0,4 / y=0,6 / zoom=1,2**, con objeto shot completo idéntico.
- SHA-256 antes/después de recuperar: `cf7a214275e6e5ad6264d61996edd7c9051429cc88eff072bdae22275ab2ea4f`.
- Decodificación completa PASS; portal/broker públicos JM activos, disco **43 GiB libres redondeados**.
