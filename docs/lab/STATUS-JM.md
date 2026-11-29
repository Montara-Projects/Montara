# STATUS — laboratorio Chema / JM

## Stage/Push: contrato G01 — 29/11/2026
- Desplegado exclusivamente JM **296bde1**, Engine **e8d50a4**, Mixer f15ff91; rama fix/jm-recovery-20261129.
- Parte de c510aa5/f4054e9; conserva encuadres y persistencia anteriores, ancestralidad Engine comprobada.
- **API Stage PASS**: dos cámaras/WAV, sync, edición, guardar/abrir, render, descarga, ffprobe y decode; 20 s 1920×1080 H.264/AAC.
- **API Push PASS**: 15 s 1080×1920 H.264/AAC, captions manuales incrustados, guardar/abrir y descarga idéntica tras reapertura.
- G01 reutilizado como contrato; sintético corto, sin actuación real ni Companion. No declarar E2E visual público.
- Fallo corregido: enlace de Engine antiguo bloqueaba nuevo worker; pin anunciado también era antiguo.
- Runtime dedicado JM conserva overlays revisados, enlace correcto y allowlist del script coherente; sin permisos ampliados.
- Fallo corregido: reapertura tras captions conservaba resultado limpio ya retirado; ahora recupera manifiesto final y rechaza trabajos activos.
- Fallo corregido: Frames persistido sin WizardJob no renderizaba; adopta plan guardado con bloqueo existente, sin prepare/sync/reedit.
- Mac: supervisor **9 PASS**, correspondencia API **3 PASS**, recuperación Node **3 PASS**.
- Linux Engine empaquetado: regresión de reapertura/adopción fría **2 PASS**, 2.22 s.
- Recorridos Owner autenticados sintéticos reales: Stage **122.53 s**, Push **52.09 s**, FFmpeg real y descarga completa.
- Dos MP4 copiados al Mac: hashes iguales a VM, ffprobe y decode completo repetidos PASS; fotogramas exportados examinados.
- Captions visibles en MP4 Push; fotogramas son resultados, no pantallas del navegador.
- **Navegador BLOCKED:** falta ejecutable chromium_headless_shell de Playwright en VM; no instalado por alcance/espacio.
- Pendiente: UI autenticada Footage→Result contra JM servido; no nueva aceptación Google o Companion.
- VM encontrada apagada al retomar: misma instancia arrancada, misma IP; idle no desactivado. Primer test había fallado antes del apagado.
- Preflight: 1.33 GiB y cero workers. Test con presupuesto 500 MiB y reserva 768 MiB. Libre final **1.24 GiB**.
- Activación tras ambos PASS y hashes, sin workers/leases activos; portal/broker activos, HTTPS health 200, otros servicios intactos respecto al preflight.
- Rollback preparado; releases anteriores conservados. Código inmutable compartido por inodo sin escribir en versiones previas.
- Sin MAIN/FER/Companion, arquitectura, nombres duplicados, nuevas herramientas o recursos cloud.
- Informe, hashes y continuación: docs/lab/JM_STAGE_PUSH_20261129.md. Test: tests/e2e_jm_stage_push_contract.py.
