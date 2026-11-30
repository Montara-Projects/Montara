# STATUS — laboratorio Chema / JM

## Runtime público preservado
- Montara **99db0ed**, Engine **e8d50a4**, Mixer **f15ff91**. MAIN/FER/Companion/Core #415 sin cambios de código/runtime.
- R2 candidato en feat/jm-r2-private-media-20261130: NO activado públicamente.

## R2 — editor real, 30/11/2026
- Base 9103faa + 5eee888; Owner IPC, R2 host-only, DynamicUser y PrivateNetwork conservados.
- AMEHC ausente; propietario autorizó TuneUp. Fragmentos reales de vídeo/audio y equirectangular cosido, originales intactos.
- App Montara real + gateway + worker systemd: importación PASS por API, no navegador.
- R2 QA: **3 objetos / 7.948.456 bytes** por catálogo tras importar.
- Stage draft/prepare aceptados; GET wizard/status posterior devuelve 503 desde gateway.
- Journal worker registra status 200 hasta 13:04:39 UTC: causa del 503 aún por aislar entre canal/hidratación/respuesta.
- Render Stage/Push, Music/Mixer y reapertura fría: BLOCKED, no alcanzados en esta intervención.
- Concurrencia: listener limitado 4 ejecutores/8 admisiones; serialización por Owner. Test PASS.
- Concurrencia real S3 larga: pendiente; detector de transferencia no produjo medición válida.
- Catálogo rechaza cambio SHA entre hash inicial y subida; sin fallback VM.
- **42 tests + 34 subtests PASS Mac**; no representan aceptación Linux completa.
- Drivers reales guardados en tests/e2e_r2_real_editor_linux.py y r2_real_editor_{client,worker}.py.
- Workers propios QA detenidos; portal/broker JM activos; disco **43 GiB libres redondeados**.
- VM autoapagada durante preparación; arrancada instancia existente sin desactivar idle.
- Work portal encontrado inactive tras arranque: no se modificó ni se declara PASS global.
- Continuación: diagnosticar 503 con estas muestras, completar módulos y descarga fría, luego concurrencia S3 real.
- Informe: docs/lab/JM_R2_REAL_EDITOR_20261130.md. Anterior: JM_R2_OWNER_IPC_20261130.md.
