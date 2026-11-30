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

## Almacenamiento / R2 — 30/11/2026
- Limpieza previa autorizada: VM 43 GiB libres; runtime público sigue **99db0ed/e8d50a4/f15ff91**.
- Rama aislada `feat/jm-r2-private-media-20261130`; transporte real R2 validado, integración pública NO activada.
- Bucket WEUR / jurisdiction default comprobado; propietario autorizó prueba real en ese bucket.
- Token exclusivo JM Object Read & Write, un bucket; credenciales privadas 0600 fuera de Git/logs.
- Montara resumable → R2 → recuperación real: 1.065.774 bytes PASS.
- INSV 90.362.209 bytes: multipart, interrupción/reanudación y SHA completo PASS; originales AMEHC rehasheados iguales.
- Linux Owner/CSRF/socket → upload handler → R2 PASS; segundo owner 404 y sin CSRF 403; no nuevo Google real.
- Recuperación fría con SHA/ffprobe temporal idénticos, scratch retirado; cancelación multipart real PASS.
- Mac 28 tests PASS; Linux transporte 10 PASS previo al último ajuste incomplete, cubierto en Mac.
- Hook opt-in no permite éxito local silencioso si R2 falla; no habilitado en servicio público.
- PENDIENTE: mapa Owner→scope, credenciales DynamicUser, hidratación antes de guardas de archivos, resultados/descargas y ciclo completo de jobs.
- No limpiar caches VM existentes hasta completar recuperación R2 y locks/referencias de trabajos; no borrar en after_request.
- Ningún despliegue/reinicio, MAIN/FER/Companion o nuevos recursos. Portal/broker JM activos; VM 43 GiB libres.
- Informe/continuación: docs/lab/JM_R2_INTEGRATION_20261130.md; referencias #324/#325/#403.
