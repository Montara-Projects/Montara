# STATUS — laboratorio Chema / JM

## Music/Mixer — 29/11/2026
- Desplegado solo JM **99db0ed**, Engine **e8d50a4**, Mixer **f15ff91** sin cambios.
- Rama `fix/jm-music-mixer-stability-20261129`; base 296bde1, arreglos anteriores conservados.
- Corrección: carga lossless compara nombre WAV restaurado exacto; conserva guardas Owner de previews.
- Corrección: Music omite Range vacío; gateway reenvía Range válido para mix-media con validador existente.
- Linux baseline proyectos/mastering/pan **14 PASS**; fuentes/Range **12 PASS**; supervisor Mac **9 PASS**.
- Owner API real aislada **PASS**: importación, análisis, previews, edición, render, recuperación tras recrear worker, mastering, Music/Range.
- Stage/Push: registro del máster PASS; no nuevos renders de vídeo en esta intervención.
- Brave autenticado servido **PASS**: tres pistas lossless/roles, escucha independiente, auto-mix, reproducción, master y descarga.
- MP3 descargado en Mac: 8 s, estéreo 44.1 kHz; ffprobe y decode completo PASS.
- Recuperación de controles API PASS; cierre/reapertura visual y Full Session largo PENDIENTES.
- Fixtures sintéticos cortos; sin nueva aceptación Google, actuación real ni Companion de exportación.
- Cierre previo Owner confirmado; cero trabajos antes de activar, rollback preparado, solo portal/broker JM reiniciados.
- Salud PASS y otros servicios/PID intactos; libre **1.23 GiB** (antes 1.24). Sin Chromium/limpieza.
- Stage/Push anteriores: 296bde1/e8d50a4, dos MP4 ffprobe/decode PASS; informe JM_STAGE_PUSH_20261129.md.
- Informe/hashes/continuación: docs/lab/JM_MUSIC_MIXER_20261129.md.
- Sin MAIN/FER/Companion, datos personales ni cambios de arquitectura.

## Almacenamiento JM — 30/11/2026
- VM: 96 GiB; antes 95 GiB usados/1.3 GiB libres (99%), después 54 GiB usados/43 GiB libres (56%).
- Borrado autorizado de archivos audiovisuales en los dos directorios privados JM, sin worker activo; se conservaron código, modelos y metadatos. Los proyectos antiguos pueden requerir reconexión de originales.
- R2: documentación histórica #324/#325 confirma puente en borrador HTTP 503, cuotas piloto sin identidad activa y jurisdicción EU no verificada. No confundir cuota con almacenamiento conectado.
- P0 pendiente: verificar estado R2 actual, habilitar transporte privado real JM, persistir objetos con integridad y limpiar temporales tras cierre/error; sin fallback persistente a VM.
- No se ha desplegado cambio de almacenamiento ni tocado MAIN/FER.
