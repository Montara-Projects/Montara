# STATUS — laboratorio Chema / JM

## Runtime público preservado
- Montara **99db0ed**, Engine **e8d50a4**, Mixer **f15ff91**. MAIN/FER/Companion/Core #415 sin cambios.
- Rama feat/jm-r2-private-media-20261130; R2 candidato **NO activado públicamente**.

## R2 — Stage 503 resuelto, 30/11/2026
- Base d0d4297. Reproducción RED: gateway falla en hydrate antes de consultar al Engine.
- Causa: Stage persiste normalized.path y reel_framing.source_path en Cache del mismo Owner; R2 omitía Cache.
- Corrección: Cache dentro del mismo root privado, sin ampliar rutas externas, symlinks, credenciales o permisos entre usuarios.
- Diagnósticos por fase/categoría sin mensajes SDK/identidades; ningún timeout cambiado ni fallback.
- Mismas muestras TuneUp; originales intactos, sin repetir multipart/tokens/recuperación fría.
- **PASS Linux real API:** import → sync → edit/save → Stage render → reopen review idéntica → download.
- MP4 **12 s / 26.632.523 bytes**, H.264 **1920×1080**, AAC **48 kHz estéreo**, decode completo exit 0.
- SHA **e70774dd9b3bdc74370c6b7d2a9ddc8cc2a31742a44df541bee40b03e016a4a1** coincide con recibo R2.
- Driver retira sólo objetos/workers propios QA al terminar; metadatos/evidencias privadas conservados.
- **35 PASS + 34 subtests Mac**; **34 PASS + 30 subtests Linux**, sin skips.
- H3 Mac bloqueado por AF_UNIX/SO_PEERCRED: Linux repetido PASS; no nueva aceptación Brave/Google.
- Driver existente tiene --stage-only; no ejecutó Push/Music/Mixer ni recuperación fría.
- Público portal/broker JM activos; **43 GiB libres redondeados**. VM arrancada al encontrarla TERMINATED, idle intacto.
- Informe nuevo: docs/lab/JM_R2_STAGE_503_20261130.md. El bloqueo anterior de JM_R2_REAL_EDITOR_20261130.md queda superado para Stage.
- Próxima fase: Push/Music/Mixer real, concurrencia S3 larga y preflight/rollback antes de cualquier activación pública.
