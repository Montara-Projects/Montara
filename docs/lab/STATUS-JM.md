# STATUS — laboratorio Chema / JM
Actualizado: 14/12/2026. Rama `fix/jm-v1-precision-final-20261214`.
## Runtime público exclusivamente JM
- Runtime efectivo **eb6f2fbc206fcda30f50c2b3dee0f5e9dbe3fd70**, API **eb9411f**, renderer **2b02cab**, Mixer **f15ff91**.
- Companion0.6.16/adaptadorJM ad9169f73dca… intactos; ninguna reinstalación.
- Bundle3.091 entradas, inventario b1810e3b84e8…; enlace Engine/worker pin emparejados y receta HTTPS200.
- Broker512MiB/CPU200%/Tasks128; PrivateNetwork/DynamicUser, S3 sólo broker; permisos exactos intactos.
- MAIN, FER, Core y Golden References sin cambios; no promoción a MAIN ni certificación V1 global.
## Referencia Mixer / Full Session preservada
- Tag inmutable publicado `jm-mixer-full-session-stable-6f94ea8`; bundle/inventario/deps/evidencias/rollback conservados.
- Frío9,2394s, cachémediana264ms/pico607ms, Save0,82s/Apply0,90s/feedback58,3ms: PASS anteriores, no repetidos.
- [Informe Mixer](JM_MIXER_FINAL_20261213.md); no cambios DSP, sonido, cachés o recursos en esta fase.
## Precisión — PASS acotados nuevos
- Ancestralidad cd7bc764→ab348e8 resuelta local+GitHub/ahead1; eb9411f hijo directo de ab348e8.
- VFR con PTS1,25s/inicios0,6–1,1/velocidades0,5–1–2: **6 Mac +6 Linux PASS**, preview/export exactos; baseline FAIL reproducido.
- Proof:126 core/receta idénticos al renderer2b02cab; pin worker corregido tras reproducir native-recipe500.
- Regresiones Montara:13tests+21subtests Mac;11+21 Linux/1deselected explícito; no nueva suite global.
- HTTPS Owner sintético:3 previews VFR/receta200; no nuevo MP4 VFR completo en Brave.
- Brave Google+Companion:Stage QA real3tomas/6s/2originales locales, 0bytes fallback cámaras,1080p/180frames/H.264/AAC.
- Stage descarga SHAidéntico; decodeAV completo; audio offset0/correlación0,99998 con fundidos existentes.
- Push QA:1080×1920/180frames,2captions incrustados vistos en Brave; descarga/decodePASS.
- Push cierre→0medios locales→nuevo worker→Result/R2 sin render; SHA42b01dd1f3fb…idéntico y6hashes de estado iguales.
## Límites y continuación exacta
- **Stage nativo no registra su MP4 final en Engine/R2**: resultado localPASS, recuperación R2 de ese resultado PENDIENTE.
- Reutilizar archivado existente al definir aceptación de resultado nativo por Owner/proyecto/generación/dispositivo/trabajo.
- No fabricar manifiestos/recibos ni confundir subir MP4 como entrada con registrar una exportación.
- Preview/export:geometría inspeccionada; fades1,5s/proxy difieren, no identidad general de píxel/apariencia certificada.
- QA Stage usa alineación manual0 y plan explícito tras rechazo automático del fragmento6s; no PASS nuevo de sync.
- Pendientes:nuevo vertical360 representativo/keyframes/offsets ampliados/máster Music/aceptación humana/Linux e2e_journey.
## Cierre y rollback
- Workers de aceptación cerrados por Owner,0activos/PID0/cgroupausente; originales/proyecto Music/planStage intactos.
- Backup5SQLite/315metadatos/4configs; rollback6f94ea8/APIab compatibleR2, sólo configs/sin restaurarDB ni borrarR2.
- HTTPS health200;~14,4GiB libres. Reversión real200 en gate fallido; runtime final eb6f conservado.
- [Informe y recuperación](JM_PRECISION_FINAL_20261214.md), [evidencia](evidence/20261214/jm-precision-gates.json).
