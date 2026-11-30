# STATUS — laboratorio Chema / JM

## Runtime público preservado
- Montara **99db0ed**, Engine **e8d50a4**, Mixer **f15ff91**. MAIN/FER/Companion/Core415 sin cambios.
- Rama feat/jm-r2-private-media-20261130; candidato R2 **NO activado públicamente**.

## R2 — Music/Mixer completos por API, 30/11/2026
- Base a8737f5. Stage 503/sync/render ya PASS; no repetido en esta intervención.
- **Music PASS Linux real:** mastering → import/playback → cierre/evicción → nueva generación → recuperación byte-idéntica.
- **Mixer PASS Linux real:** import/análisis → edición fader/pan → save → render → R2 → cierre/evicción → controles+master recuperados sin rerender.
- Dos cierres: **7 archivos / 6.163.288 bytes** por cierre, **0 medios locales restantes**; no contar dos veces como ahorro único.
- Mezcla/máster descargados antes/después idénticos; decode completo PASS.
- Muestras TuneUp originales intactas. WAV anteriores de instrumento eran silencio; prueba Mixer usa L/R del máster existente, no instrumentos independientes.
- Contratos conectados: library Music, manifiestos AudioProjects y alias exactos Mixer→Uploads registrados.
- WorkspaceGate sólo admite mix.mp3 regular referenciado por AudioProject del mismo Owner; rutas/symlinks ajenos rechazados.
- **Push parcial:** edición/render/captions/descarga PASS; comparación review cold falla. NO aceptación completa de recuperación.
- Driver guarda diagnósticos antes/después para separar metadatos efímeros de cortes; siguiente fase exacta.
- **22 PASS Mac**, **13 PASS Linux**, focales de almacenamiento/audio/guard; sin repetir benchmark multipart, tokens, IPC ni Stage.
- API real aislada con SessionStore QA; no nueva aceptación visual Brave/Google.
- PrivateNetwork/DynamicUser y host-only S3 conservados; objetos/medios/worker sólo propios QA limpiados.
- Portal/broker JM activos, **43 GiB libres redondeados**. VM ya RUNNING, sin reinicios públicos.
- Informe: docs/lab/JM_R2_PRODUCTS_20261130.md. Referencias G07/G08 consultadas sin restauración masiva.
- Continuación: resolver comparación Push cold, luego concurrencia S3 y preflight/rollback antes de activar público.
