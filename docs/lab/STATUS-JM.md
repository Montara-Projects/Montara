# STATUS — laboratorio Chema / JM

## Persistencia y última fase — 29/11/2026
- Rama `fix/jm-recovery-20261129`; **desplegado c510aa5**, Engine **f4054e9**, Mixer f15ff91.
- Engine f4054e9 desciende de 2ce8b0a: UI 44e8b38 y encuadres anteriores conservados.
- Guardado por proyecto de borrador Captions y fase: JSON atómico existente, bloqueo y revisión optimista.
- GET/POST wizard/editor-state: Google Session, Origin/CSRF, Owner workspace/generación y proyecto actual exacto; sin ruta libre.
- Captions conserva texto, tiempos/palabras, estilo, posición/tamaño/color/fuente/efecto y título sin aplicar ni renderizar.
- Draft no sustituye cue_track aplicado ni edit_plan/project.json. Proyectos anteriores pueden recuperar captions aplicados vía GET compose.
- Autosave + flush antes de abrir otro proyecto; aviso si se cierra con cambios pendientes; conflictos/error de guardado visibles.
- Projects usa resume=saved; recupera fase válida Frames/Edit, Captions, Mix o Result, con fallback si falta resultado.
- Result recuperado no inicia otro render de originales; ninguna reimportación automática.
- Recuperadas piezas G08 perdidas: restoredProject, sources, track_types y audioProject; controles/almacén audio conservados.
- Mixer de vídeo guarda/restaura controles con el estado del proyecto; G08 Audio-only conserva su recuperación Mix.
- **Linux 21 PASS + 30 subtests**, 13.19 s: Owner gateway/Unix admission/SQLite temporales, CSRF, dos propietarios, conflicto y metadatos.
- **Engine empaquetado Linux HTTP REOPEN PASS**: nueva app sin memoria, abrir proyecto y recuperar borrador/fase; sin render.
- Proyecto/cortes/cámara/duración/zoom/HV/movimiento/velocidad/audio y captions aplicados byte-idénticos en prueba sintética.
- **Mac Node 3 PASS** de controlador/selección de fase; **correspondencia API 3 PASS**; bridge existente PASS.
- No E2E visual nuevo en Brave ni render completo; no declarar todo Full Session/Windows aprobado.
- Activación solo JM con cero workers y leases activos; backups de portal/broker/env, rollback preparado.
- Postflight: salud HTTPS 200, ruta sin sesión 401; 52 JSON reales idénticos; otros servicios con mismo estado/PID.
- Libre final medido **1.34 GiB**. Sin borrar proyectos, medios, modelos, backups o referencias.
- Los textos nunca guardados antes de este cambio no son recuperables. Recargar pestañas antiguas para activar autosave.
- Informe/evidencia y límites: `docs/lab/JM_RECOVERY_20261129.md`; prueba reproducible `tests/jm_recovery_http_check.py`.
- No trabajo sobre duplicados, MAIN, Companion ni arquitectura. Sin nuevas PR ni despliegues ajenos.
