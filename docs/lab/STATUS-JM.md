# STATUS — laboratorio Chema / JM

## Runtime público preservado
- Montara **99db0ed**, Engine **e8d50a4**, Mixer **f15ff91**. MAIN/FER/Companion/Core #415 intactos.
- Music/Mixer y Stage/Push: informes JM_MUSIC_MIXER_20261129.md y JM_STAGE_PUSH_20261129.md.

## R2 / Owner IPC — 30/11/2026
- Rama `feat/jm-r2-private-media-20261130`, candidato **9103faa + 5eee888**, NO activado públicamente.
- Socket/dispatcher Owner existente: media_owner hydrate/archive con sesión+CSRF+workspace+generación.
- Peer web UID, propiedad, ledger/cgroup/PID/UID y referencias contenidos verificados; no keys/URLs del cliente.
- Config S3 root-only instalada para broker host jmlab; token anterior, sin secretos a workers.
- PrivateNetwork=yes y DynamicUser=yes conservados y comprobados en worker systemd real.
- QA real AMEHC: IPC→worker FFmpeg→archivo R2→descarga MP4, ffprobe/decode PASS; 838.626 bytes.
- Otro Owner, generación antigua y ruta externa rechazados. Worker no puede leer config del host.
- Error y cancelación: scratch limpio; close_owner: cgroup vacío antes de evicción, ediciones idénticas.
- Cliente de QA usa exec limpio, sin memoria heredada del cliente S3 del broker.
- Fence final de selección activa fuera del Owner: **12 PASS** focales Mac.
- Mac **47 PASS + 38 subtests**; Linux **27 PASS + 10 subtests** (IPC/broker/gateway H3).
- Identidades QA SessionStore, no nuevo Google Login; worker fixture FFmpeg, NO E2E Stage/Push/Mixer visual.
- Hooks gateway hidratación/archivo opt-in conectados; flags/config pública todavía sin activar.
- Rollback QA ejercitado; objetos/worker QA retirados. Público portal/broker activos; libre **42.83 GiB**.
- Pendiente público: E2E editor real, candidato/rollback, concurrencia/latencia para transferencias largas.
- Informe exacto: docs/lab/JM_R2_OWNER_IPC_20261130.md; anterior JM_R2_LIFECYCLE_20261130.md.
