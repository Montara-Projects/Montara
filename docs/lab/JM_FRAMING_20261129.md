# LAB-JM — encuadre, zoom y Push 360 — 29/11/2026

## Resultado

**ACTIVADO en JM (segunda intervención):** bundle `1f9707e`, incorpora UI `44e8b38` / candidato `a95814f`, Engine `2ce8b0a`. El bloqueo descrito abajo es histórico; cierre Owner confirmado en Brave y broker. Véase `JM_RECOVERY_20261129.md`.

- Montara UI: `44e8b3841dd38f56f9fc3a1e324dd3ab4d4816d4`.
- Pin reproducible de candidato: `a95814faf225f30bd0258bb3d9df6361375d331f`.
- Engine aislado: `2ce8b0aa52c4bf039b8b97d9d1211e53ef5f65ef`, descendiente directo de `2afcb03983fb1717eca135bf541e2385ab8d7cc6`.
- No cambios en MAIN, Companion, Mixer ni otros laboratorios. No se fusionó ninguna rama histórica.

## Referencias y causa

G04 `f819e7d`, G05 Montara `bdcd2784` / Engine `e07970e`, G10 `b01f2bae` / `ec78ce49`: se conservan el editor existente, sus coordenadas normalizadas, proyección canónica, recetas y guardado shot-local. No downgrade de Engine ni reconstrucción de controles.

El encuadre existente calcula el centro permitido con el tamaño de toda la cámara antes de ajustar su aspecto vertical. Con zoom 1 fuerza el centro aunque el recorte 9:16 tenga espacio a izquierda/derecha. El renderizador hacía primero un crop proporcional a la cámara y después recortaba verticalmente por el centro. El visor 360 fijaba tanto canvas como proyección a 16:9.

## Cambios del candidato

- Flat-camera: límites calculados con el ancho/alto real del recorte, controles Horizontal y Vertical independientes, zoom y los demás valores se conservan al mover cada eje.
- Engine: `filtergraph(spec, aspect_ratio=None)` reutiliza la fórmula existente; Push vertical ajusta primero el rectángulo 9:16. Stage y otros callers conservan la semántica anterior. Letterbox/mix mantienen su tratamiento previo.
- Proyección WebSphere: aspecto explícito, canvas 360×640 para Push y 640×360 para Stage; shader usa el mismo aspecto al construir el rayo. Borde visible y altura acotada en el visor existente.
- Vista de tomas y exportación reutilizan la misma geometría. Caché versionada solo para flat crops de Push afectados; no invalidación global por guardar otra toma.
- Payloads conservan project_id, revisión, índice y apply_to_source=false; framing/movement siguen siendo guardados por toma.
- El movimiento está limitado al área disponible del original: si el recorte ya cubre toda una dimensión, no se inventa imagen fuera de sus bordes.

## Pruebas reales

- **Mac: 32 PASS, 8.53 s. Linux: 32 PASS, 9.62 s.**
- Comando Engine: `python -m pytest -q tests/test_push_crop_parity.py tests/test_single_shot_editor_isolation.py tests/test_stage_shot_continuity_isolation.py tests/test_flat_framing.py`.
- **Frontend: 9 PASS:** `node --test tests/framing-geometry.test.cjs tests/stage-shot-isolation.test.cjs`.
- Bridge existente PASS; correspondencia privada 3 PASS + 453 subtests PASS.
- FFmpeg real: fotogramas verticales de fuente sintética con cuadrantes de colores; panorámica horizontal a zoom 1, desplazamiento vertical, comparación de píxeles review/export y proyección equirectangular contra rayos del visor.
- API Engine real: encuadre/movimiento guardados y recuperados; los segmentos hermanos, continuidad y decisiones de otras cámaras permanecen iguales.
- Evidencia visual: comparación de cuatro encuadres examinada en el Mac. Fuentes y resultados sintéticos mínimos, sin vídeos del usuario.
- Solo fotogramas y clips focalizados de ~1 segundo de baja resolución; ningún montaje/canción completo, sin carga de modelos.
- El fixture histórico de cambio de cámara fallaba también en 2afcb03: dos cámaras eran archivos vacíos idénticos y el saneamiento de ingest eliminaba la segunda por duplicada. Se corrigió el fixture con contenidos distintos y metadatos de nombre; ni la validación de fuentes ni las expectativas fueron debilitadas.
- Dos fallos iniciales adicionales se debían a ejecutar tests con cwd de Montara en vez de Engine; se repitió desde Engine. Sin skips para ocultar errores.
- No aceptación humana nueva en Brave ni prueba de render nativo Companion; no se modificó el Companion.

## Bloqueo de publicación y continuación exacta

Se prepararon bundles inmutables separados, backup de las configuraciones JM y rollback. El preflight encontró un worker JM en done, sin ingest, bloqueo de proyecto o render FFmpeg. La activación intentó únicamente el cierre autenticado del broker por job_id y generación; no detuvo directamente systemd ni editó SQLite.

El directorio del socket de operador es root:root 0700. El socket es root:root 0660, pero el broker exige la identidad de operador (UID 986); esa identidad no puede atravesar el directorio. El intento devuelve PermissionError antes de enviar la operación. **No se cambiaron permisos, grupos, capacidades, autenticación ni ledgers.**

Se abortó antes de cambiar los pines de portal/broker. El portal anterior volvió a arrancar; el worker existente permanece intacto. Los bundles preparados no son código servido.

Para continuar: cerrar la sesión JM mediante la ruta Owner existente `POST /urano/v1/projects/<workspace-id>/close`, usando una sesión Google/CSRF válida de su propietario; confirmar stopped/cgroup vacío con el broker. No usar cookies inventadas ni reparar el ledger. Alternativamente, coordinar con el responsable del broker una vía de operador realmente utilizable. Después repetir preflight y activar únicamente JM con ambos pines del candidato, verificar nuevo worker y hashes antes de declarar despliegue PASS.

Rollback preparado: configuraciones anteriores de portal, broker y release.env; servicios JM únicamente. No mover alias compartidos de Engine ni eliminar bundles o backups por espacio.

Postflight final: portal y broker activos; HTTPS público health 200; manifiesto servido e80bf09. Libre observado 2.07 GiB, tras preparar copias de código inmutables; no se borraron medios ni proyectos.
