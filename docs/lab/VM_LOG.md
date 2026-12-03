# Registro de administración de la VM de pruebas

Una línea por acción de administrador (`sudo`). Sin contraseñas, tokens ni llaves.

| Fecha (UTC) | Quién | Autorizó | Acción |
|---|---|---|---|
| 2026-11-03 | Codex | Chema | Preflight inicial 0.60 de JM: árbol limpio, ningún proceso multimedia y ninguna sesión bloqueada; sin cambios a FER. |
| 2026-11-03 | Codex | Chema | Segunda comprobación 0.60 de JM, ahora con estado autenticado del wizard: `waiting_review`, sin procesos ni locks. |
| 2026-11-03 | Codex | Chema | Repetición inmediatamente anterior a instalar 0.60: JM limpio y libre; wizard `waiting_review`. No se canceló ninguna exportación del usuario. |
| 2026-11-03 | Codex | Chema | Instalación solo JM fijada a `5a65f509a7b7c2ac628fd8fcb455df119d38f3c2`; submódulos exactos, preflight/warmup y reinicio de su servicio `:8101`. FER sin cambios. |
| 2026-11-03 | Codex | Chema | Verificación autenticada posterior: 0.60 `5a65f50`, engine `affe97a4`, mixer `f15ff91c`, HTML y scripts servidos correctamente. |
| 2026-11-03 | Codex | Chema | Lectura autenticada del estado del trabajo JM antes de preparar 0.60: `waiting_review`, sin exportación en curso; sin cambios a FER ni medios. |
| 2026-10-29 | Claude (vía Cloud Shell de amehc) | Chema | `deploy/vm/admin_setup.sh`: paquetes del sistema, usuarios `jm` y `fer` (HOME en 750, linger), bloqueo `montara-bench` |
| 2026-10-29 | Claude | Chema | Instalación de Montara para `jm` (`claude/jupiter-gcp-vm`, servicio de usuario en `127.0.0.1:8101`) |
| 2026-10-29 | Claude | Chema | `deploy/vm/lab_logins.sh`: usuario de acceso propio para `jm`; instalación de `fer` copiada del checkout de `jm`, en `127.0.0.1:8102` |
| 2026-10-30 | Fernando (`fgardel00`) | Fernando | Checkout experimental `/home/fer/montara-jupiter` con su propio entorno; sin servicios nuevos (según JÚPITER-GCP-01) |
| 2026-10-30 | Claude (comando pegado por Chema) | Chema, a petición de Fernando | Copia de los originales más grandes de `/home/jm/montara-data` a `/home/fer/lab-clips/originales` (propietario `fer`) |
| 2026-11-02 | Codex | Chema | Read-only JM checkout status before opening the test tunnel. |
| 2026-11-02 | Codex | Chema | Read-only JM commit verification before opening the test tunnel. |
| 2026-11-02 | Codex | Chema | Read-only JM session timing lookup for the reported audio. |
| 2026-11-02 | Codex | Chema | Read-only saved local-mix plan lookup for audio diagnosis. |
| 2026-11-02 | Codex | Chema | Read-only JM media-worker activity and working-tree check. |
| 2026-11-02 | Codex | Chema | Rechecked JM inactivity and clean working tree immediately before the update. |
| 2026-11-02 | Codex | Chema | Ran existing montara-update for jm only: main 9d4a560, user service on 127.0.0.1:8101; no FER service changes. |
| 2026-11-02 | Codex | Chema | Read-only authenticated verification of JM version, served page/scripts and mixer policy after the update. |
| 2026-11-02 | Codex | Chema | Read-only JM working-tree/media-process check and nonblocking session-lock probe before the metadata-only update; clean tree, no active jobs, FER untouched. |
| 2026-11-02 | Codex | Chema | Rechecked JM clean tree, media processes and session locks immediately before installing 0.58; no active work, FER untouched. |
| 2026-11-02 | Codex | Chema | Ran existing montara-update for JM only: main f902ccc (PR #66), private service 8101; no FER changes. |
| 2026-11-02 | Codex | Chema | Authenticated JM version verification succeeded; a check incorrectly expected version text inside static HTML, so this attempt stopped before checking the download. |
| 2026-11-02 | Codex | Chema | Repeated authenticated version/HTML and previous-session MP3 download verification with the corrected HTML check: 0.58 f902ccc, no tags/artwork, compressed audio packets unchanged. |
| 2026-11-02 | Codex | Chema | Read-only recent JM video-project inspection for lighting audit; latest two-video project found, older-record scan stopped on missing-path permission error; no service/project edits. |
| 2026-11-02 | Codex | Chema | Extracted six bounded before/after frame samples and read existing colour statistics from JM latest project; gamma 1.25 comparison only, no source changes or FER access. |
| 2026-11-02 | Codex | Chema | Extracted two midpoint gamma 1.65 comparison frames for lighting audit; candidates only, originals and live settings untouched. |
| 2026-11-02 | Codex | Chema | Extracted two midpoint tone-curve comparison frames; inspected locally, no project settings, engine or service changes. |
| 2026-11-02 | Codex | Chema | Read-only detailed JM project/coverage/edit-plan/export inspection: two source durations and overlap verified, proxy-derived final identified; no user project or FER changes. |
| 2026-11-03 | Codex | Chema | Read-only JM export-manifest index/schema scan (three retained exports) to answer Fernando’s historical telemetry request; no projects, services or FER changes. |
| 2026-11-03 | Codex | Chema | Read-only duration/performance summary of the same three JM manifests; historical 628.2 s manifest absent, no render launched or media changed. |
| 2026-11-03 | Codex | Chema | Read-only JM preflight before 0.59: clean checkout and one matching media process; no deployment performed. |
| 2026-11-03 | Codex | Chema | Read-only JM preflight repeated with shell processes excluded; no service or project changes. |
| 2026-11-03 | Codex | Chema | Read-only JM process/worker-lock check: one actual FFmpeg process active, no locked session; left it running and deferred deployment. |
| 2026-11-03 | Codex | Chema | Read-only JM preflight after acceptance: clean checkout, four active FFmpeg processes, no locked audio session; left the render running and deferred restart. |
| 2026-11-03 | Codex | Chema | Rechecked JM checkout, FFmpeg activity and worker locks while preparing rollout: four FFmpeg workers still active; no restart. |
| 2026-11-03 | Codex | Chema | Authenticated read-only JM wizard status: export running at 77.75% overall, 25.82% export-stage progress; no project edits. |
| 2026-11-03 | Codex | Chema | Authenticated read-only JM wizard check: previous export completed at 100%; no cancellation. |
| 2026-11-03 | Codex | Chema | Final JM preflight: clean checkout, zero active media workers and no locked audio sessions; FER untouched. |
| 2026-11-03 | Codex | Chema | Existing montara-update installed main 662c06a (0.59 plus browser history #69) for JM only, service 8101; no FER or global FFmpeg changes. |
| 2026-11-03 | Codex | Chema | Authenticated post-update version/HTML/script verification: 0.59, engine 5877eacb, mixer f15ff91c; companion 0.6.0 verified separately on the Mac. |

| 2026-11-04 | Codex/JM | Chema: diagnóstico y limpieza | `sudo -u jm`: inventario de disco y diagnose.py, solo lectura; 48 GiB usados, 49 libres, datos JM ~28 GiB; sin borrar ni alterar FER. |

| 2026-11-04 | Codex/JM | Chema: biblioteca compartida de pruebas | Un `sudo bash`: creado grupo montara-media y directorio compartido `/srv/montara-lab/media` (2770), añadidos JM y FER al grupo; no se movieron ni borraron originales ni se reinició FER. |

| 2026-11-04 | Codex/JM | Chema: carpeta común de ensayos | Un `sudo bash`: comprobado acceso lectura/escritura/recorrido con `runuser` para JM y FER; ambos OK. Sin acceso a sus archivos ni cambios de servicio. |

| 2026-11-04 | Codex/JM | Chema: actualización 0.61 | `sudo -u jm`: preflight de solo lectura; checkout limpio, cero procesos multimedia y sesiones bloqueadas, wizard done; nada reiniciado. |
| 2026-11-04 | Codex/JM | Chema: actualización 0.61 | `sudo -u jm`: segundo preflight inmediatamente antes de instalar; mismos resultados, trabajo del usuario conservado. |
| 2026-11-04 | Codex/JM | Chema: actualización 0.61 | `sudo -H -u jm bash`: fetch previo al despliegue; detenido por comprobación de referencia origin/main antigua, antes de checkout o reinicio. |
| 2026-11-04 | Codex/JM | Chema: actualización 0.61 | `sudo -H -u jm git log`: diagnóstico de solo lectura de origin/main; confirmada referencia antigua; FER intacto. |
| 2026-11-04 | Codex/JM | Chema: actualización 0.61 | `sudo -H -u jm bash`: fetch con refspec explícito, fast-forward main 58e4134, submódulos fijados y user_install offline; reiniciado solo JM:8101, retención 60 GB habilitada. |
| 2026-11-04 | Codex/JM | Chema: actualización 0.61 | `sudo -u jm`: verificación autenticada HTTP/version/scripts/pines y configuración de retención tras instalar; sin tocar proyectos ni FER. |
| 2026-11-04 | Codex/JM | Chema: abrir versión nueva | Primer intento de verificación SSH no llegó a ejecutarse: VM TERMINATED. `montara-start` la encendió y reutilizó el túnel; segunda verificación sudo registrada arriba completada. Página 0.61 abierta, Companion 0.6.2 verificado; FER no reiniciado por nosotros. |

| 2026-11-04 | Codex/JM | Chema: editor sin luz manual, conservar automático | `sudo -u jm`: preflight de solo lectura para 0.62; limpio, cero tareas multimedia y sesiones bloqueadas; wizard waiting_review, proyecto intacto. |
| 2026-11-04 | Codex/JM | Chema: editor sin luz manual, conservar automático | `sudo -u jm`: preflight repetido inmediatamente antes de instalar 0.62; mismo estado libre, no se cancela ninguna tarea. |
| 2026-11-04 | Codex/JM | Chema: editor sin luz manual, conservar automático | `sudo -H -u jm bash`: fetch explícito y fast-forward main a6c49ce, submódulos fijados y user_install offline; solo servicio JM:8101, FER intacto. |
| 2026-11-04 | Codex/JM | Chema: verificar y abrir 0.62 | `sudo -u jm`: verificación HTTP autenticada de versión a6c49ce, engine a13dc640, mixer f15ff91 y JS sin editor manual con automático conservado. Companion Mac actualizado al mismo motor; montara-start reutilizó túnel 8101 y abrió la página. Sin cambios a FER. |

| 2026-11-05 | Codex/JM | Chema: encuadres automáticos de músicos y abrir versión nueva | `sudo -u jm`: preflight de solo lectura; árbol limpio, cero procesos multimedia/bloqueos y wizard waiting_review. |
| 2026-11-05 | Codex/JM | Chema: actualizar sin interrumpir trabajos | `sudo -u jm`: segundo preflight inmediatamente antes de instalar 0.63; mismo estado libre, no se cancela ninguna tarea. |
| 2026-11-05 | Codex/JM | Chema: instalar la versión validada | `sudo -H -u jm bash`: fetch explícito, fast-forward main a 2a1cbe7, pin engine 0fc0ceb4 y user_install offline; solo JM:8101. FER intacto. |
| 2026-11-05 | Codex/JM | Chema: verificar y abrir Montara | `sudo -u jm`: HTTP autenticado confirmó 0.63/2a1cbe7, engine 0fc0ceb4, mixer f15ff91, JS de músicos y luz automática preservada. Companion Mac 0.6.2 actualizado al mismo motor, mezclador conservado. Sin cambios a FER. |

| 2026-11-05 | Codex/JM | Chema: aislar músicos conservando cabezas | `sudo -u jm`: preflight de solo lectura para 0.64; limpio, cero trabajos multimedia y bloqueos; wizard waiting_review. |
| 2026-11-05 | Codex/JM | Chema: actualizar la versión validada | `sudo -u jm`: segundo preflight inmediatamente antes de instalar 0.64; libre, no se cancela ninguna exportación. |
| 2026-11-05 | Codex/JM | Chema: instalar 0.64 | `sudo -H -u jm bash`: fetch explícito/fast-forward main d9f9cab, engine d4e59670 y user_install offline; reinicio solo JM:8101. FER intacto. |
| 2026-11-05 | Codex/JM | Chema: comprobar y abrir 0.64 | `sudo -u jm`: HTTP autenticado verificó 0.64/d9f9cab, engine d4e59670, mixer f15ff91 y editor plano hasta 6×. Companion Mac 0.6.3 al mismo engine; mezclador conservado; se reutiliza túnel 8101 y se abre la página. |

| 2026-11-05 | Codex/JM | Chema: corregir color y calidad del render | `sudo -u jm`: preflight de solo lectura antes de instalar 0.65; estado de JM y bloqueos multimedia, sin tocar FER. |
| 2026-11-05 | Codex/JM | Chema: instalar la corrección validada | `sudo -u jm`: segundo preflight inmediato, antes de actualizar JM a 0.65; nunca se cancela un render para instalar. |
| 2026-11-05 | Codex/JM | Chema: instalar 0.65 | `sudo -H -u jm bash`: fetch explícito y fast-forward main e8a8c83, engine 6283d87e, user_install offline y reinicio solo JM:8101; FER intacto. |
| 2026-11-05 | Codex/JM | Chema: comprobar y abrir la actualización | `sudo -u jm`: HTTP autenticado, versión y pines de JM; Companion Mac 0.6.4 con engine 6283d87e y mixer f15ff91 conservado. Se reutiliza el túnel; FER intacto. |

| 2026-11-05 | Codex/JM | Chema: recuperar último proyecto y abrir móvil | `sudo -u jm`: lectura del estado, nombre y cantidad de vídeos/máster del proyecto actual, además de trabajos/bloqueos. Cloudflare quick tunnel abierto con el helper existente, sin sudo; no se modifica FER. |
| 2026-11-05 | Codex/JM | Chema: instalar sonrisas, audio y recuperación móvil | `sudo -u jm`: segundo preflight inmediato de JM antes de instalar 0.66; comprobar procesos y bloqueos sin cancelar trabajos, FER intacto. |
| 2026-11-05 | Codex/JM | Chema: instalar la 0.66 validada | `sudo -H -u jm bash`: fetch explícito, fast-forward main 2a3104c, engine bfb964c3 y user_install offline; reinicio solo JM:8101. Proyecto y datos conservados, FER intacto. |
| 2026-11-05 | Codex/JM | Chema: verificar proyecto y acceso móvil | `sudo -u jm`: HTTP autenticado verifica 0.66/2a3104c, engine bfb964c3, mixer f15ff91, proyecto con dos vídeos y máster; Cloudflare responde 200 autenticado y conserva 401 sin acceso. Companion 0.6.5 al mismo motor; FER intacto. |

| 2026-11-06 | Codex/JM | Chema: diagnosticar cargas lentas y errores de audio | `sudo -H -u jm`: sólo lectura, últimas sesiones y logs acotados; primer intento sin ejecución por sintaxis y reintento correcto. HTTP autenticado de versión/estado sin imprimir credenciales. VM 0.67, wizard waiting_review; sin reinicio, cancelación ni cambios en FER. |

| 2026-11-07 | Codex/JM | Chema: diagnosticar carga de cuatro horas y errores de exportación | `sudo -H -u jm`: lecturas acotadas de registros de subidas/journal, metadatos y sync_map; agregados por fase y matriz máster/cámara. Sin alterar fuentes, sincronía, proyecto activo ni FER. VM encontrada apagada; encendida para continuar el diagnóstico autorizado. |

| 2026-11-08 | Codex/JM | Chema: investigar cámara fija excluida, relleno y glitch verde | `sudo -u jm` preflight y `sudo -H -u jm` lecturas de estado/inputs, artefactos, historial acotado y claves de caché; copiar únicamente audio de análisis y un proxy corto para comparar en el Mac. Sin alterar proyectos, offsets, fuentes, configuración ni FER. Contraste local: onset inestable frente a sincronía espectral verificada; original Sony comparado con proxy de imagen corrupta. |
| 2026-11-10 | Codex/JM | Chema: diagnosticar, validar e instalar la corrección de Stage en JM | `sudo -u jm`: lectura del estado y del journal, prueba FFmpeg en directorio aislado y preflight del servicio de usuario JM antes de la instalación. Los cambios locales de entrada y las decisiones de tomas se verifican por contenido. |

| 2026-11-29 | Codex/JM | Propietario: continuar contratos API y desplegar exclusivamente JM si pasan las pruebas | Arranque de la instancia existente tras encontrarla TERMINATED; `sudo python3` para activación inmutable únicamente del portal JM, con backup y rollback, comprobación de inactividad y servicios protegidos. Sin nuevos recursos, cambios de broker/Engine/Mixer, proyectos o Companions. |

| 2026-11-29 | Codex/JM | Propietario: recuperar encuadre/zoom y desplegar solo JM si pasa | Preparación inmutable de candidato JM/Engine, backup y preflight; intento de cierre vía broker rechazado por permisos de su socket. Se abortó la activación y se reanudó el portal anterior; sin detener workers, cambiar pines, permisos o datos. |

| 2026-11-29 | Codex/JM | Propietario: activar encuadres mediante Owner y conservar proyectos | Portal nativo conectado a close_owner autenticado; cierre confirmado en Brave/broker sin stop forzado. Activación inmutable JM 1f9707e / Engine 2ce8b0a, backup y preflight, reinicio solo portal/broker JM; 52 JSON idénticos y otros servicios/PID conservados. Sin cambios de permisos, ledger o datos. |

| 2026-11-29 | Codex/JM | Propietario: persistencia y recuperación, desplegar solo JM si pasan pruebas focales | Activación inmutable JM c510aa5 / Engine f4054e9, tras cero workers/leases y backup de portal/broker/env. Reinicio solo portal/broker JM, salud/hash/PID comprobados; 52 JSON iguales y otros servicios intactos. Sin cambios de permisos/SQLite ni render completo. |

| 2026-11-29 | Codex/JM | Propietario: continuar estabilidad Stage/Push y desplegar solo JM si pasa | Arranque de VM existente encontrada TERMINATED. Staging/activación inmutable 296bde1 / Engine e8d50a4 tras dos MP4 verificados, cero workers/leases y backup. Corrección de enlace/pin de worker y copia dedicada de launcher con overlays conservados. Solo portal/broker JM reiniciados; otros servicios sin cambios durante activación. Sin SQLite manual, permisos ampliados o recursos nuevos. |

| 2026-11-29 | Codex/JM | Propietario: estabilizar Music/Mixer y desplegar solo JM si pasa | Candidato inmutable 99db0ed, overlay exact-hash y pruebas aisladas; cierre Owner confirmado, cero leases/workers, backup y activación solo portal/broker JM. Engine/Mixer sin cambios; otros servicios/PID conservados. Libre 1.23 GiB, sin limpieza/Chromium. |

| 2026-11-30 | Codex/JM | Propietario: continuar R2 exclusivamente JM | Arranque de la instancia existente encontrada TERMINATED, sin cambios de recursos/idle. `sudo python3` SELECT read-only de asociaciones Owner/workspace: 2, correctas y únicas; sin imprimir identidades ni modificar SQLite. Tests bajo usuario JM y runtime público intacto. |

| 2026-11-30 | Codex/JM | Propietario: conectar IPC Owner/R2 y probar aislamiento sin activar público | `sudo` para código QA root-owned, copia no sobrescrita de credencial existente a configuración host root-only, workers transitorios con perfil existente PrivateNetwork/DynamicUser y dispatcher Owner existente. Pruebas FFmpeg/R2, cancel/error, cgroup y cleanup de objetos propios; sin nuevos servicios persistentes ni cambios de runtime público. |

| 2026-11-30 | Codex/JM | Propietario: aceptación R2 editor real aislado; autoriza TuneUp | VM autoapagada a 12:56:34 UTC: arranque de la instancia existente sin alterar idle/recursos. sudo para QA root-owned y workers transitorios con app real/perfil existente; credenciales sólo host. Importación real y catálogo R2 3 objetos; status gateway 503 bloquea aceptación. Sólo workers propios QA cerrados; público JM no actualizado/reiniciado. 43 GiB libres redondeados. |

| 2026-11-30 | Codex/JM | Propietario: resolver 503 R2/Stage desde d0d4297, sin activar público | Arranque de instancia existente encontrada TERMINATED, idle/recursos intactos. sudo sólo para actualización QA root-owned y workers transitorios propios con app real y protecciones existentes. Reproducción hydrate/Cache, corrección y Stage 12 s validado; cierre/limpieza exclusivamente propios del driver. Público JM sin despliegue/reinicio; 43 GiB libres redondeados. |

| 2026-11-30 | Codex/JM | Propietario: aceptación R2 Push/Music/Mixer aislada desde a8737f5 | VM encontrada RUNNING. sudo para código QA root-owned y workers transitorios propios; mismos pines/protecciones. Resolución de library/AudioProjects/enlaces internos de Mixer y guard de master guardado; muestras originales intactas. Cierres y limpieza sólo de workspaces/objetos propios QA. Público no activado/reiniciado; sin cambios MAIN/FER/Companion/Core415. |

| 2026-11-30 | Codex/JM | Propietario: resolver sólo Push frío desde 106e679/b121e95 | VM RUNNING. sudo sólo para candidato/driver root-owned y workers transitorios QA con protecciones existentes. Comparación diagnósticos, preservación mtime y Push cold completo; 29 medios/100.648.281 bytes evictados con SHA y cero locales, restauración/descarga sin rerender. Sólo objetos/workers propios QA retirados; público no desplegado/reiniciado, datos ajenos intactos. |

| 2026-11-30 | Codex/JM | Propietario: concurrencia real R2 desde 6535009, sin público | VM RUNNING. sudo sólo para código/dispatcher QA root-owned y dos workers transitorios reales con DynamicUser/PrivateNetwork. 148 MB TuneUp→R2, controles Owner B, cola limitada, interrupción/resume/abort reales y limpieza sólo propia. Original Mac verificado; copias de entrada de prueba retiradas por hash. Servicios públicos sin cambios/reinicio, 43 GiB libres. |

| 2026-11-30 | Codex/JM | Propietario: candidato final R2 desde 8e4ee34, sin activar | VM RUNNING. sudo sólo para QA, tres workers transitorios reales, dos multipart R2 y cierre/reapertura Owner tercero; recuperación rollback/readback negativo, limpieza únicamente propia. Bundles root-owned nuevos 7d72f39/2033397/6535009, manifiestos y units preparadas/validadas sin cargar; launcher final smoke. Sin reinicios públicos, cuotas/permisos públicos intactos. 42,02 GiB finales, original TuneUp intacto. |

| 2026-12-01 | Codex/JM | Propietario: reparar definitivamente GET result R2 y desplegar sólo JM | sudo para prueba R2/UID aislada, nuevos bundles/Engine, cierres autenticados y checkpoints verificados; backup consistente SQLite/configs antes de cambios. Activación intermedia rechazada por enlace Engine; rollback R2 2033397 sin pérdida, nuevo bundle 5c95954/cac3f6e con enlace y worker real verificados. Sólo portal/broker JM reiniciados, sin cambios MAIN/FER/Companion/Core415. Reapertura pública fría descarga bytes/SHA idénticos sin render, cierre/evicción propia confirmados; originales Mac/R2 intactos. |

| 2026-12-01 | Codex/JM | Propietario: reparar P0 privado/Back y retirar verificador duplicado, sólo JM | sudo para diagnóstico privado SELECT/read-only, comprobación Owner/workspace/generación, restauración exacta de 4 fuentes autorizadas por huella/SHA y archivado/readback R2; 252 JSON intactos, sin reimport/render ni originales Mac modificados. |
| 2026-12-01 | Codex/JM | Propietario: ejecutar reparación y despliegue exclusivo JM con rollback | sudo para bundles nuevos inmutables, launcher aislado y tests Linux, cierres Owner autenticados/checkpoint confirmados, backups SQLite consistentes/configs y activaciones JM. Final 017de1e/cac3f6e/f15ff91, mantiene 5e6251d/ebccd15 y rollback R2; PID/estado ajenos preservados. Sin cambios MAIN/FER/staging236/Companion/Core415, nuevos tokens cloud, servicios ni recursos. |
| 2026-12-01 | Codex/JM | Propietario: reparar P0 de medios y validar concierto existente | Lectura acotada de sesión real, fuentes ausentes, metadatos, ledger y R2 de JM. Recuperación de siete fuentes desde copias verificadas o proxies regenerados de originales identificados; backup previo, actualización veraz de registros de fuentes y SHA/readback R2, 50 JSON de edición idénticos. Cierre mediante Owner autenticado, sin stop forzado. Preparación de bundles inmutables JM/Engine y pruebas Linux aisladas; activación pendiente de checkpoint. Sin cambios a MAIN/FER/Companion/staging236/Core415. |

| 2026-12-01 | Codex/JM | Propietario: terminar P0 sobre concierto abierto hasta descarga final | sudo para controles y pruebas privadas, bundles inmutables 26743b4/b5732b8/7c2b637 y Engine 5e8e4f3, backups SQLite consistentes/configs, cierres Owner confirmados y renovación sólo JM. Activación final 7c2b637; DynamicUser/PrivateNetwork, cuotas y PID ajenos comprobados. Aceptación Brave Google real hasta Result/Download, MP4 H264/AAC 35s con 18 captions, SHA R2/API/Mac idéntico; evicción verificada y reapertura fría sin nuevo render, artefactos/settings/captions idénticos. Papelera y originales intactos. 35,96 GiB libres. Sin cambios MAIN/FER/Companion/staging236/Core415 ni nuevas credenciales/servicios. |

- 2026-12-01 · Codex/JM · autorizado por el propietario, bloque C Stage: lectura de runtime/ledger/R2 y copia privada de metadatos del proyecto existente; preparación root de bundles inmutables Montara 92acce0/Engine c013f79 y b517bf4/Engine 83e7088, dependencias existentes, manifest/hash y pruebas Linux. Sin importación/sincronización ni cambios Companion.
- 2026-12-01 · Codex/JM · bloque C: cierre autenticado Owner confirmado de generación 18; checkpoint y recuperación R2 con cero medios locales y artefactos idénticos. Backup consistente SQLite/configuración; primer intento revertido automáticamente al rechazar correctamente un campo extra de manifiesto. Activación posterior JM 92acce0/c013f79 comprobada, demás servicios conservados. Siguiente activación b517bf4/83e7088 y aceptación real aún en curso; detalles en JM_STAGE_EDITOR_C_20261201.md.

- 2026-12-02 · Codex/JM · propietario, bloque C y reparación del parpadeo: cierres autenticados/checkpoint confirmados de generaciones 19–21 y activaciones exclusivas JM con backup consistente y rollback R2; actual 843a3fe/83e7088, reproducción continua desactivada. Reapertura normal Brave generación 22, 4/4 artefactos y 60/60 metadatos Push idénticos; 34,28 GiB libres. sudo sólo lectura privada acotada, fixture de dos previews existentes y su copia cifrada a Mac, sin modificar originales ni render completo. Credenciales no exportadas. Sin cambios MAIN/FER/staging236/Core415/Companion.

- 2026-12-02 · Codex/JM · bloque C autorizado: VM existente encontrada TERMINATED tras apagado de madrugada, arrancada sin cambiar recursos/configuración. Preparados bundles inmutables 8019cb2/deb62bd/c6c5736 y preflight estricto; cierres Owner 22/24 confirmados con checkpoints idénticos y backups consistentes. Activaciones exclusivas JM hasta deb62bd/83e7088; otros servicios preservados. Worker 25 con PrivateNetwork/DynamicUser; broker 512 MiB/200%/128. c6c5736 preparado, no activado. Ningún render final/import/sync ni cambio Companion/Core/MAIN/FER/staging236.

- 2026-12-02 · Codex/JM · bloque C autorizado: cierre Owner 25, activación exclusiva c6c5736 y reapertura fría 26 con seis metadatos/60 hashes Push idénticos y cero audiovisuales previos. Tras autoapagado por inactividad, arranque de la VM existente sin cambiar recursos/configuración; no se deshabilitó montara-idle. Preparación y preflight estricto del bundle 25a4726/83e7088, cierre Owner 27 confirmado y checkpoint idéntico, backups SQLite/configuración consistentes y activación exclusiva portal/broker JM. Worker 28 ejecuta bundle nuevo con PrivateNetwork/DynamicUser; seis metadatos y 60 hashes Push idénticos. PID/estado de servicios ajenos preservados; 33,26 GiB libres tras recuperación. Rollback R2 c6c5736 conservado. Sin import/sync/render final ni cambios MAIN/FER/staging236/Core/Companion.

- 2026-12-03 · Codex/JM · bloqueo D autorizado: sudo para lectura privada de logs, namespace y UID del worker, comparación de proof/core y reproducción del500; ninguna relajación de aislamiento. Candidato19b7c98 probado en intérpretes reales3.11/3.12, bundle inmutable y proof original intacto. Cierre Owner29 confirmado/checkpoint idéntico, backups SQLite/configuración, activación exclusiva portal/broker JM con rollback R2 a25a4726. Worker30 y endpoint público native-recipe200/15 tomas/2 fuentes verificados; 6 metadatos y60 hashes Push idénticos. Sin cambios MAIN/FER/staging236/Core/Engine/Companion/player/UI. El render final permanece pendiente.

- 2026-12-03 · Codex/JM · bloque E autorizado: sudo sólo para lectura acotada de runtime/proof/manifiesto/logs/catálogo propio y driver privado de aceptación Owner por gateway público. Apertura de proyectos existentes Stage/Push y vuelta a Stage mediante API normal, sin import/sync/render/compose ni cierre/reinicio. 17HTTP200; seis metadatos Stage y60Push idénticos;3.076 entradas del bundle19b7c98 verificadas; ningún POST render nuevo. Descargas existentes/hash contrastados con Mac/Companion y catálogoR2 Push. Documentación/GoldenReference, sin cambios de código/runtime ni otros entornos; Stage final sigue local en Companion, no se declara archivadoR2 inexistente.
