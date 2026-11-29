# JM — despliegue de encuadres y continuación de persistencia — 29/11/2026

## 1. Activación realizada

Código de portal/bundle: `1f9707eedf55aee7134a5a24b8c4fb8e25ae8d10`, descendiente del candidato `a95814f`, UI `44e8b38`, Engine `2ce8b0aa52c4bf039b8b97d9d1211e53ef5f65ef`. Mixer f15ff91 intacto. No se repitieron las pruebas de encuadre aprobadas.

El portal nativo no monta el blueprint que tenía la ruta Owner de cierre. Se conectó el gateway existente a su callback broker con op close_owner. Página autenticada GET native/close y POST sin selector de propietario/proyecto, con Origin, CSRF, workspace resuelto por servidor y generación. Inspección del worker rechaza actividad de Wizard/Whisper antes del cierre. No se modificaron sockets, grupos, capacidades ni SQLite directamente.

Prueba Linux: 18 PASS + 30 subtests (13.22 s) de gateway y cierre Owner con dos identidades, CSRF, trabajo ocupado y selector ajeno. Brave real con sesión Google existente mostró “Editor session closed safely. Saved projects preserved.” No hubo detención forzada. Preflight adicional comprobó cgroups sin FFmpeg/ffprobe, Wizard done y sin ingest ni bloqueo; postflight confirmó worker cerrado, broker sin leases activos.

Activación inmutable con backup de tres configuraciones JM. Portal/broker activos; HTTPS health 200, GET close sin sesión 401. 52 JSON permanecen idénticos por SHA-256; servicios ajenos con estado y PID iguales. Manifiesto leído del bundle activo confirma ambas revisiones; ningún worker nuevo creado solo para probar. No equivale a aceptación visual nueva del visor servido. Espacio libre observado 1.77 GiB; no se borró material.

Rollback: conservar bundles previos y copias privadas de portal.conf/broker.conf/release.env. Antes de revertir, cerrar por Owner cualquier nuevo worker y confirmar ausencia de trabajos. Restaurar únicamente esas configuraciones JM, daemon-reload y reiniciar portal/broker JM. No tocar servicios ajenos ni alias globales. Rollback preparado; no se ejecutó ida/vuelta tras activar.

## 2. Persistencia — investigación acotada, no reparación completa

Referencias: G01 Montara 67f7f35 / Engine 9af275b conserva recuperación de edición en CI; G08 fuente 736eee61/4fd72bf conserva almacén audio Owner atómico y revisión optimista. Ambos mecanismos ya existen en JM: no sustituirlos ni degradar Engine.

Hechos comprobados:
- web/montara.js rememberOpenEdit guarda fase y parte del estado en sessionStorage, sin persistencia por proyecto del borrador de captions. cap.list se mantiene en memoria y compose escribe cue_track.json solo al aplicar.
- Engine GET /api/v1/wizard/compose YA devuelve cue_track y overlay_spec. Reutilizarlo; no crear otro formato de captions.
- urano/native_owner_browser_bridge.js al abrir vídeo desde Projects impone step footage y resume=footage.
- Bootstrap montara.js, incluso con savedEdit, usa done->Result/waiting_review->Frames y no restaura fielmente Captions/Mix/Edit.
- Engine server/wizard.py _create_wizard_project añade sufijos automáticamente. No se ha sustituido ese contrato todavía.
- Prueba manual de código aislada en Mac (TemporaryDirectory, sin medios): AudioProjects save -> nueva instancia get conserva fader, pan, mute, EQ y FX; un Owner distinto no obtiene el proyecto. PASS parcial de audio, no suite completa. Python de sistema carece de pytest: intento de esa suite no ejecutado, sin instalar nada.

## Continuación exacta, en orden

1. Tarea 2: usar proyecto sintético y APIs existentes de edición para matriz guardar->cerrar->reabrir de cortes/duración/cámara/zoom/HV/movimiento/velocidad/captions/audio. Aislar pérdida en autosave frente a restauración. Guardar borrador captions mediante persistencia del proyecto existente sin componer ni borrar track previo; cargar GET compose. Mantener optimistic revision/Owner en toda escritura. No afirmar que los nueve campos pasan porque JSON no cambió durante despliegue.
2. Tarea 3: persistir última fase con el estado del proyecto existente y restaurarla desde Projects; mantener resultado válido y evitar Make/reimport. Validar Edit, Captions, Mix y Result tras nueva sesión de navegador y nuevo worker, con dos propietarios.
3. Tarea 4: extender contrato de creación para conflicto explícito; UI Replace/Rename/Cancel. Replace requiere preparar y guardar nuevo proyecto antes de sustituir la referencia anterior, comprobar actividad y recuperación ante fallo. No invocar delete antiguo antes del commit nuevo ni reutilizar sufijos silenciosos. Probar carreras y cancelación con datos sintéticos.

No hubo cambios de implementación en tareas 2–4 durante este bloque: despliegue seguro consumió la mayor parte del límite de 20 min. No renders completos ni cambios MAIN/Companion. Mantener autorización y broker existentes.


## Segunda intervención: persistencia y fase (implementado y validado focalmente)

- Montara candidato `c510aa5`, Engine `f4054e9` (descendiente de 2ce8b0a; encuadres conservados). Sin cambios Companion, Mixer, MAIN, nombres duplicados o arquitectura.
- `server/editor_state.py` conserva estado de UI y borrador de captions por proyecto con atomic_write_json existente, bloqueo y revisión optimista. No reescribe edit_plan.json, project.json ni cue_track.json aplicado.
- Contrato cerrado GET/POST `/api/v1/wizard/editor-state`: sesión/CSRF/workspace/generación en gateway, project_id exacto en Engine, esquema y tamaño acotados, sin selector de archivo. Conflictos 409 conservan el estado previo.
- Captions: autosave de texto, tiempos, palabras, posición, tamaño, color, fuente, efecto, estilo y título; flush al abrir otro proyecto y aviso al cerrar con cambios pendientes. Fallos de guardado visibles; no dependencia exclusiva del cierre de pestaña.
- Si un proyecto anterior carece de borrador, recupera los captions aplicados desde GET compose existente. Un borrador nuevo no reemplaza el vídeo ni los captions aplicados.
- Projects consulta la fase guardada y abre resume=saved. Bootstrap restaura Frames/Edit, Captions, Mix y Result cuando son válidos; un trabajo realmente activo sigue en progreso. Una fase sin artefacto válido cae a la fase anterior disponible.
- Result restaurado no inicia otra exportación de originales. Reabrir no llama Make/reimport ni crea otro proyecto.
- G08: recuperados parámetro restoredProject, sources, track_types y rama audioProject que faltaban en el frontend activo; mantiene controles/almacén audio y revisión existentes. Se guardan también controles del Mixer de vídeo en el estado del proyecto.

### Evidencias y límites

- Linux 21 PASS + 30 subtests (13.19 s): gateway real con sesiones SQLite temporales, Owner/broker admission y Unix socket; handler de recuperación real de Engine, dos propietarios, CSRF inválido, proyecto ajeno, conflictos, symlinks, estado inválido y reapertura de archivo.
- Mac Node 3 PASS: controlador real de guardado extraído del frontend, revisiones, separación de proyectos, fase válida y guardia durante restauración; no navegador humano.
- Correspondencia API: 3 PASS. Nuevas llamadas GET/POST editor-state y lectura compose revisadas explícitamente; matriz incluye métodos no admitidos. Bridge existente PASS.
- Engine Linux real empaquetado: `tests/jm_recovery_http_check.py` PASS. Crear proyecto sintético -> guardar borrador por HTTP -> nueva app sin estado anterior -> abrir proyecto por HTTP -> recuperar borrador/fase. project.json, edit_plan y cue_track aplicado quedaron byte-idénticos. Datos de cortes/cámara/duración/zoom/HV/movimiento/velocidad/ajuste de audio comprobados sin render.
- No prueba visual nueva en Brave ni E2E audiovisual completo; no se afirma aceptación humana o todo Mixer Full Session. El test HTTP utiliza el mismo Engine/runtime desplegado, en carpeta temporal aislada, no un worker de usuario.
- Dos fallos iniciales de harness: faltaba generación en las cabeceras; copia de fixture del bundle no registraba configure_worker. Corregido el montaje de prueba sin quitar comprobaciones. Primera correspondencia detectó llamadas nuevas sin inventario; revisadas y registradas explícitamente.
- Los borradores perdidos antes de este cambio no pueden recuperarse si nunca se guardaron; cue_track aplicado sí se conserva. Las pestañas antiguas deben recargar para usar el guardado nuevo.

### Despliegue y rollback

Activación limitada a portal/broker JM tras verificar cero workers y cero leases activos. Bundles inmutables, backup privado de portal/broker/env y postflight de salud/hash/PID. No se detuvo ningún worker ni se tocó el ledger. La revisión final y espacio medido se registran en STATUS-JM.
Rollback: si no hay actividad, restaurar las tres configuraciones JM anteriores desde el backup privado, daemon-reload y reiniciar solo portal/broker JM. Si existe worker, cerrarlo mediante Owner y confirmar stopped primero. Conservar bundles/metadata y no borrar editor_state.json: una versión antigua simplemente no lo usa.

Postflight final: bundle c510aa5 / Engine f4054e9 activos, portal/broker saludables, HTTPS health 200 y ruta privada sin sesión 401. 52 JSON reales idénticos; demás servicios con el mismo estado/PID. Espacio libre medido 1.34 GiB. No se declara validación nativa Windows ni Full Session completo en este bloque.
