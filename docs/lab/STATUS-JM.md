# STATUS — laboratorio Chema / JM

## Runtime público preservado
- Montara **99db0ed**, Engine **e8d50a4**, Mixer **f15ff91**; sin cambios MAIN/FER/Companion.
- Music/Mixer y Stage/Push anteriores: informes JM_MUSIC_MIXER_20261129.md y JM_STAGE_PUSH_20261129.md.

## R2 — continuación 30/11/2026
- Rama `feat/jm-r2-private-media-20261130`, candidato **d41aa8d**; NO desplegado.
- Token anterior y bucket WEUR/default conservados; autorización de propietario para pruebas reales vigente.
- Catálogo JSON Owner/workspace en StateDirectory existente: refs, SHA y recuperación por proyecto, sin nueva DB/servicio.
- Checkpoint valida copia remota íntegra antes de evicción; conserva JSON/ediciones y rechaza symlinks, locks y estados activos.
- Hook de hidratación antes del guard + carga inicial y referencia de uploads opt-in implementados.
- Broker opt-in jmlab archiva tras cgroup vacío y antes de liberar ledger; error R2 conserva stopping.
- Mac **79 PASS + 53 subtests**; Linux **20 PASS** de transporte/workspace/broker.
- Registro Owner real: 2 asociaciones correctas/únicas verificadas read-only; sin SQLite modificada.
- AMEHC: 8 archivos / **96.557.945 bytes** retirados y recuperados en instancia fría, SHA y ediciones iguales.
- MP4/MP3 restaurados: ffprobe/decode PASS; originales rehasheados iguales.
- 360: INSV raw preservado; NO aceptación de edición 360 cosida. Audio de mismo reloj extraído del vídeo real.
- Prueba host QA, NO recorridos completos de API Stage/Push/Mixer ni navegador público.
- BLOQUEO DE ACTIVACIÓN: worker PrivateNetwork=yes; falta factory/IPC Owner hacia almacenamiento en broker host.
- No desactivar PrivateNetwork ni entregar credencial global del bucket a workers; callbacks aún no habilitados en runtime.
- Pendiente: archivo/hidratación por petición y descarga real, prueba completa de cierre/reapertura, entonces despliegue JM.
- VM encontrada TERMINATED, misma instancia arrancada; idle intacto, portal/broker activos; libre **42.87 GiB**.
- Informe y continuación exacta: docs/lab/JM_R2_LIFECYCLE_20261130.md.
