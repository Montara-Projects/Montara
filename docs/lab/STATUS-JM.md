# STATUS — laboratorio Chema / JM

## Runtime público preservado
- Montara **99db0ed**, Engine **e8d50a4**, Mixer **f15ff91**. MAIN/FER/Companion/Core415 intactos.
- Rama feat/jm-r2-private-media-20261130; candidato R2 **NO activado públicamente**.

## R2 — Push frío resuelto, 30/11/2026
- Base 106e679 + b121e95. Music/Mixer fríos PASS anteriores conservados, no repetidos; Stage tampoco repetido.
- Diagnóstico reutilizado: 22 diferencias sólo en thumbnail_asset/preview/preview_ready/thumbnail/thumbnail_status.
- Causa: descarga R2 cambiaba mtime; Engine incluye mtime_ns de vídeo y máster en claves de miniatura/preview.
- Corrección mínima: catálogo existente conserva mtime_ns validado y lo restaura tras SHA; Engine sin cambios.
- Entradas legacy sin timestamp legibles; no se inventa una fecha histórica.
- **Push PASS API Linux:** editar/render/captions → cierre → evicción → nueva generación → reapertura → descarga idéntica sin rerender.
- Review completo, timeline/revisión, shot editado, inputs/settings/stages y compose idénticos; no se excluyeron campos.
- Cortes, cámaras, duraciones, framing/zoom, movimiento, captions/tiempos, audio/sync y exportación preservados.
- **29 medios / 100.648.281 bytes**, **0 locales restantes** en cada cierre; mismo lote, no duplicar ahorro.
- MP4 **8 s / 1080×1920 H.264 + AAC**, **3.516.879 bytes**; ffprobe + decode completo PASS. Objetos/workers sólo QA retirados, evidencias privadas conservadas.
- **2 tests timestamp PASS Mac + 2 Linux**; 15 tests de almacén PASS durante desarrollo, sin skips.
- Ensayos iniciales NameError y timeout de cierre corregidos/documentados; final confirma close_owner normal.
- Driver puede consultar estado autenticado tras pérdida de reply; no aumenta timeout IPC ni presume cierre.
- PrivateNetwork/DynamicUser, Owner/CSRF/generación y S3 sólo host conservados. API QA, no nueva prueba Brave/Google.
- Portal/broker públicos JM activos, sin despliegue/reinicio. Informe: docs/lab/JM_R2_PUSH_RECOVERY_20261130.md.
- Continuación: concurrencia S3 larga + preflight/rollback/aceptación visual antes de activar público.
