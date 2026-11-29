# STATUS — laboratorio Chema / JM

## Recuperación ordenada — 29/11/2026
- Rama `fix/jm-recovery-20261129`; código desplegado `1f9707e`.
- **Tarea 1 PASS activación:** UI `44e8b38` / candidato `a95814f`, Engine `2ce8b0a`, Mixer f15ff91 conservado.
- Causa del bloqueo: blueprint Owner close no montado en portal nativo; no bastaba con existir en el repositorio.
- GET/POST native/close reutilizan Google Session, CSRF, Owner workspace, generación y close_owner del broker.
- Guards rechazan sesión ajena, body con proyecto arbitrario, CSRF inválido, edición activa y Whisper activo.
- Linux: 18 PASS + 30 subtests de gateway/Owner; no se repitieron 32 tests de encuadre ya aprobados.
- Brave autenticado: “Editor session closed safely. Saved projects preserved.” Broker confirmó cierre; sin stop forzado ni cambio de permisos/ledger.
- Portal y broker JM activos; HTTPS health 200; cierre sin sesión 401; 52 JSON de proyecto idénticos antes/después.
- Manifiesto activo 1f9707e / 2ce8b0a; nuevo worker se asignará al reabrir. No se declara prueba visual nueva de encuadre.
- Otros servicios mantienen estado/PID. MAIN/FER, Companion y datos ajenos intactos. Libre observado: **1.77 GiB**.
- Rollback privado: backup portal+broker+release.env previo; bundles anteriores conservados. Sin alias compartidos.
- **Tarea 2 EN CURSO:** causas concretas de persistencia identificadas; ninguna migración o escritura en proyectos reales.
- Audio: prueba focal aislada PASS de reapertura de fader/pan/mute/EQ/FX y rechazo de propietario ajeno.
- Pytest local de audio no ejecutable con Python del sistema (no pytest); no se instalaron dependencias ni se declara esa suite PASS.
- Captions: borrador vive en memoria; cue_track.json se escribe al aplicar, no con cada edición. GET compose ya lo recupera.
- Cuts/cámara/framing/movement: guardado Engine existente conservado, sin evidencia nueva de pérdida o reparación general.
- **Tarea 3 PENDIENTE:** Projects fuerza step=footage; bootstrap prioriza estado Engine sobre última fase.
- **Tarea 4 PENDIENTE:** _create_wizard_project numera carpetas automáticamente; no se implementó Replace aún.
- Continuación exacta y matriz de aceptación: `docs/lab/JM_RECOVERY_20261129.md`.
- Intervención limitada a 20 min. Sin renders completos, nuevas PR, despliegues MAIN ni cambios Companion.
