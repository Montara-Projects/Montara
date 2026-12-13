# JM — activación 9fe8690 y certificación de concierto, 12–13/12/2026

## Alcance y versiones

Sólo LAB-JM. Se activó el bundle inmutable `9fe8690140676934441062bffc53174c6803cbc3`, seguido de las correcciones focalizadas `6f32cb36babea33ae0e208626021d005f3785dac` y `8f28e2bc08d0957fc384d7d1e1c1681a097c56e1` y `f706d1a82c2b3cc818491a1d1056298ad24c1ac9`, seguido de `e509b15` y **`0297cb5b2e36dffc1948bbe8e729ce52b2201cc8`, actualmente activo**. Portal y broker tienen el mismo WorkingDirectory y Health local 200. La entrada HTTPS anónima redirige a autenticación (302); Brave habitual abrió el editor con su sesión Google existente.

Se mantienen Engine API `ab348e8f77f397e03cea2006343bdacb3347601c`, renderer nativo `2b02cab44cd2619eaaac423b13dd6a1aee6b5809`, Mixer vendor `f15ff91c1b80fc5f157099dcd9451d958d553ae6` y Companion instalado 0.6.16. No se desplegó VFR `eb9411f`. El adaptador JM es `ad9169f73dca3b1835ae1527d202ddf0a821824f17a8f11341e9e44c84b17201`: únicamente este perfil recibió el helper que transmite el panorama del plan aprobado; el resto del mapa de perfiles queda idéntico. No hubo reinstalación.

## Cierre administrativo, datos y despliegue

- Generación 45: la VM estaba detenida y se arrancó con la autorización vigente. El script temporal antiguo no existía ni estaba ejecutándose. Se verificó unidad y cgroup exactos ausentes antes de usar las API existentes del ledger; ninguna edición SQL manual ni terminación forzada.
- Se respaldaron consistentemente cinco SQLite y 2.941 JSON de proyectos/sesiones. Checkpoint R2 de 331 archivos sin evicción; los 2.941 metadatos permanecieron idénticos. Las trece mezclas y los dos resultados originales se conservaron.
- Dos resultados descargados directamente de R2 y comprobados: 16.562.676 bytes / SHA `8ce7f74f7f8b1ee768cf3872a4d857c10d5edc5a43533064171c2acacf04b6a7`; 16.418.480 bytes / SHA `1d7cd9adb09b7b96227bc2180fa576cd25f551420248d1a2209bd4c31508f023`.
- `9fe8690` se construyó desde el bundle activo `a49b2f1` verificado: cinco archivos de producto y manifiesto; 3.086 entradas verificadas, incluidos los dos enlaces operator-pinned. `6f32cb3` cambia sólo los dos gates y el manifiesto del bundle anterior. Ambos inventarios, manifiestos y adaptador se verificaron antes de activar.
- La generación 46 de aceptación se cerró por la ruta HTTPS Owner autenticada, con archivado y limpieza del broker. Hubo un 503 transitorio durante el cierre; ledger `stopped`, unidad inactiva/cgroup vacío y posterior respuesta HTTP 200 confirmaron el cierre. Se revocó la sesión temporal de mantenimiento.
- Las pruebas editan una copia privada identificada de los metadatos del concierto real (13 canciones, 14 pistas, 3.224,044 s), reutilizando fuentes verificadas. No se reimportó ni se repitió la detección. El JSON de la sesión original sigue con el mismo SHA, sus trece mezclas y sus dos resultados.

## Brave real y cuello de botella demostrado

Se usó Brave habitual y el HTTPS público de JM. Connect Companion mostró el permiso normal del navegador y después «Companion connected». Resume latest abrió las trece canciones de la copia. La reapertura cacheada recuperó exactamente los controles de las catorce pistas; se comparó `mixChanges()` con el valor guardado. No se certifica todavía su latencia con una muestra suficiente.

| Medida | Antes a49b2f1 | Brave 9fe8690 | 6f32cb3 HTTPS API |
|---|---:|---:|---:|
| Guardados Apply All | 13 POST / 105 s entre primero y último | 1 POST, 13 ventanas, 1.683 ms | 1 POST, 13 ventanas, 1.005 ms |
| Consulta previa del Mixer | Sin muestra comparable | 4.908 ms; Owner 4.103 ms, Engine 2,1 ms | 5 muestras: mediana 667 ms, rango 648–918 ms |
| Aviso visual Apply All | Sin medida | 3,2 ms | Pendiente Brave |
| Save Mix, sólo POST | Sin medida comparable | 640,5 ms; Owner 18,2 ms, Engine 4,2 ms | Pendiente medida UI completa |
| Aviso visual Save Mix | Sin medida | 3,9 ms | Pendiente Brave |

La operación completa Apply All en Brave 9fe tardó **al menos 6.771 ms**, sumando la consulta previa y el POST; no cumple el objetivo de dos segundos. No confundir el POST de 1.683 ms con toda la espera del usuario. En dos pistas frías se observaron respuestas de cabeceras en 21.746 y 29.874 ms, con unos 16 s en Owner y menos de 0,6 s en Engine; esos tiempos no incluyen necesariamente la transferencia completa.

El GET exacto `/montara/mix/<id>` lee el job/plan en memoria del worker Owner, pero ambos gates hidrataban audio antes de atenderlo. `6f32cb3` lo trata como metadatos, igual que el estado Session existente. Se conservan autenticación, generación, aislamiento y validación del handler; las rutas de pista, FX, resultado y referencia mantienen recuperación/archivado R2. No se introdujo un guardado asíncrono ni se relajó la consistencia antes de render/cierre.

Muestras pequeñas: se publican valores individuales, mediana/rango de cinco GET; **no p95**. La comparación API posterior no equivale a una nueva medición visual. Evidencia sanitizada: [Brave 9fe](evidence/20261212/brave-9fe-measurements.json).

## Pruebas focalizadas de la corrección adicional

- Mac: **44 tests y 4 subpruebas PASS**. Linux: **44 tests y 4 subpruebas PASS**. Archivos: `test_r2_draft_gateway.py`, `test_r2_workspace_lifecycle.py`, `test_native_owner_workspace_gate.py`.
- Regresiones nuevas: estado sin hidratación, anónimo rechazado y pista que sigue recuperando audio frío desde almacenamiento verificado.
- Comando Mac: `TMPDIR=/private/tmp <python-qa> -m pytest -q tests/test_r2_draft_gateway.py tests/test_r2_workspace_lifecycle.py tests/test_native_owner_workspace_gate.py`. La primera ejecución Mac encontró siete fallos del fixture por el alias `/var`→`/private/var`; se repitió con directorio temporal canónico, sin cambiar expectativas ni controles de seguridad. Entornos QA temporales, sin instalaciones globales.
- Las 35 pruebas Python, 12 JS y paridad PCM cero de 9fe son evidencia acreditada anterior, no pruebas repetidas hoy.

## Concierto real por HTTPS API y Companion instalado — PASS técnico

Evidencia: [mezcla real](evidence/20261212/real-concert-api.json) y [recuperación final 8f](evidence/20261212/final-8f-https.json). Son pruebas API, no sustituyen el render visual en Brave.

- Generación 47, runtime `6f32cb3`: la misma copia de trece canciones/catorce pistas; sin nueva detección ni importación. Apply All atómico conservó controles iguales en las trece canciones. Se añadieron únicamente en la copia una EQ de +1 dB y reverb 0,08 para probar también controles no nulos, conservando panorama y ganancias revisados.
- Companion 0.6.16 y perfil JM aprobado mezclaron una canción completa de **82,5 s con 14 originales locales**: 82,84 s de operación / 82,0 s DSP, 3.302.921 bytes. Se registraron 258 instantáneas de progreso real con catorce pistas y estados queued/working/ready. Primera muestra queued a 623 ms y working con una pista activa a 932 ms; esto no acredita la meta visual de 500 ms. Una muestra del proceso local registró 31,9 % CPU y unos 861 MiB RSS.
- Plan, ganancias, panorama, EQ, FX y recibo validado aceptados. El servidor reutilizó el MP3 local: descarga idéntica, SHA `9fb4fd70d86d745222a1b3873bcb0aa1571e4505435c0b93e22e533fad6622dd`. **Cero POST de rangos originales, cero bytes de originales transferidos** y ninguna carpeta de rangos en la copia. Sólo viajó el MP3 terminado hacia JM/R2.
- ffprobe: MP3 estéreo, 44.100 Hz, **82,500 s**. Decodificación completa FFmpeg exit 0. La primera petición del driver omitió Range y fue correctamente rechazada 416; se completó el resultado existente con dos rangos válidos, sin modificar controles ni repetir la mezcla.
- R2 confirmó el mismo SHA/tamaño y se verificó una lectura completa. Después del cierre, cero medios audiovisuales gestionados permanecían locales. Las trece mezclas siguen en los metadatos privados y el manifiesto del concierto original permanece idéntico con sus dos resultados.
- El GET Session terminal todavía archivaba las rutas de preescucha existentes: se midieron 5.273 ms en Owner con Engine 3,7 ms. Regresión RED (503 al rechazar ese archivo redundante) y GREEN con `8f28e2b`: se excluye únicamente ese sondeo de metadatos del archivado; uploads, resultados reales y barrera de cierre mantienen verificación R2.
- Generación 48, runtime **8f28e2b**: reapertura y cinco GET terminales reales por HTTPS, Owner 16,5–21,1 ms y Engine 3,7–6,3 ms. Latencia total mediana **1.154 ms**, rango **944–1.552 ms**; la diferencia restante está fuera del worker y no justifica ampliar CPU. Recuperación fría del mismo MP3 por dos rangos HTTPS, SHA idéntico y **ningún render nuevo**.
- Generaciones 45–48 en stopped; PID 0/cgroups ausentes y cero reservas pendientes. La copia de QA queda conservada y fechada por detrás de la fuente para que Resume latest vuelva al concierto original; no se borra ningún proyecto ni resultado.
- Se detectó un temporal de descarga R2 interrumpida de 73.206.150 bytes fuera del catálogo de archivos locales gestionados. Coincidía con un recibo existente: se verificó otra lectura completa desde R2, SHA/tamaño, inode/mtime sin cambios, ausencia de descriptores abiertos y Owner inactivo. Sólo entonces se retiró ese duplicado temporal y su directorio vacío, archivo por archivo; cero temporales de esa operación al final. No se retiró ningún proyecto, original ni resultado permanente. Revisar el drenaje de descargas R2 durante futuras sustituciones del broker; no se implementó una nueva política de limpieza.

## Recursos, reversión y límite de aceptación

Broker conserva MemoryMax 512 MiB, CPUQuota 200 % y TasksMax 128. Se observaron unos 64 MiB anónimos y 436 MiB de caché de archivos; `memory.events` registró presión en el límite, cero OOM y cero procesos eliminados. No se amplió CPU/RAM. Aproximadamente 20 GiB libres; worker conserva PrivateNetwork y DynamicUser, sin credenciales S3.

Los backups privados contienen configuración anterior, SQLite y metadatos. Reversión inmediata preparada y compilada: cerrar por Owner y confirmar cero reservas/cgroups; ejecutar el procedimiento privado que verifica inventario y restaura sólo los tres archivos de configuración JM al bundle **6f32cb3**, daemon-reload y arranque coordinado broker/portal. El perfil Companion es el mismo. No restaurar una SQLite antigua ni borrar objetos R2. También se conservan los bundles 9fe/a49 y el respaldo del mapa de perfiles. No se ejecutó una reversión de runtime como prueba nueva.

El control nativo de Brave perdió el foco y después falló por límite de rondas durante el primer tramo. No se atribuye a Montara. La continuación posterior utilizó únicamente la pestaña Montara del Brave habitual y completó la mezcla, progreso, descarga y recuperación descritos debajo. La aceptación técnica real sustituye aquel pendiente; no se presenta como una nueva aceptación humana ni como certificación global de rendimiento.


## Continuación: aceptación real en Brave habitual — PASS funcional

Evidencia: [Brave 8f, concierto real](evidence/20261212/brave-8f-real-concert.json) y [Brave f706, guardado y recuperación](evidence/20261212/brave-f706-real-save-recovery.json). Se conserva la sesión Google existente y el permiso normal de Companion; no se usó una sesión administrativa para esta prueba.

- Se encontró nuevamente la VM detenida y se arrancó la instancia existente con la autorización vigente. Tras recuperar la salud, la generación 49 ejecutó `8f28e2b`; la generación 50 ejecutó `f706d1a`. Los demás servicios/configuraciones no se editaron. No se atribuye una causa al apagado sin evidencia adicional.
- La copia real mantiene 13 canciones, 14 pistas y 3.224,044 s. En Brave se incrementó un fader +1 dB sólo en esa copia, se aplicó a las trece canciones y se guardó la canción de 82,5 s. Panorama, ganancias base, EQ y efectos se comprobaron en los controles recuperados. El manifiesto original permanece byte a byte idéntico, con sus trece mezclas y dos resultados.
- Los botones reales Confirm y Export selected songs ejecutaron el plan local aprobado. Companion mezcló **14 originales locales**, con **63,6 s DSP / 64,329 s de POST nativo**. Quince instantáneas de progreso registran actividad y finalización de las catorce pistas. Cero POST de originales y cero POST segment; sólo el MP3 terminado se transfirió a JM/R2.
- Estado visual «Mixing songs» a 10,2 ms, pero primer registro de preparación local a unos 12,24 s y catorce pistas activas a unos 17,96 s: **no se acredita el objetivo de 500 ms para actividad real**. Dos sondeos nativos iniciales devolvieron 404 antes de registrarse el trabajo; los siguientes y la mezcla terminaron correctamente.
- Download MP3 se pulsó desde la interfaz real. Este Brave no expone `showSaveFilePicker`; se utilizó el selector nativo existente de Companion y su guardado. Dos clics concurrentes abrieron dos solicitudes de carpeta; ambas devolvieron la misma carpeta y se conservó un único MP3. No se modificó Companion. La exclusión mutua se adelanta ahora al propio selector.
- MP3 descargado: **3.302.921 bytes, SHA-256 `f016ec23283322a12db18761301f35bed155bfdaa958ed7f5bcb46ffe7f1eb7b`**. ffprobe: estéreo 44.100 Hz, 82,500 s; decodificación completa FFmpeg exit 0. Este SHA difiere de la prueba API anterior porque el fader cambió realmente.
- Tras cerrar generación 49 por Owner, ledger stopped y **cero medios audiovisuales gestionados locales**. Lectura completa de R2: mismo SHA/tamaño. El helper `get` limitado a objetos sintéticos rechazó correctamente la primera verificación por tamaño; se usó `processing_file`, que verifica el objeto completo y limpia su propio temporal, sin ampliar límites.
- Reapertura en Brave bajo `f706d1a`: el resultado existente se recuperó por HTTPS, **3.302.921 bytes**, mismo SHA. Play cambió a Pause y el audio alcanzó readyState 4/duración 82,5 s; se pausó al terminar la comprobación. No hubo render nuevo. La recuperación fría del recurso tardó **21.769 ms**, demora pendiente de optimización.

## Guardado sin GET redundante — f706d1a

El GET de referencia previo a Save Mix consumía una segunda ida y vuelta. Ahora el POST incluye `mixer_job`: el handler usa la tabla existente del mismo worker, valida identificador/estado/directorio Owner, bloquea referencias en importación, rechaza referencias ajenas/caducadas y valida la ruta antes de persistir. No considera un job inexistente como «sin referencia». Se conserva el lock y guardado atómico de todos los límites. La respuesta sólo incluye `has_reference`, nunca la ruta privada; las canciones con referencia mantienen su ruta de procesamiento servidor. No se crea ningún servicio, caché de autorización, base de datos o cambio DSP.

| Operación completa en Brave | 9fe inicial | 8f posterior | f706 actual |
|---|---:|---:|---:|
| Apply All, 13 canciones | ≥6.771 ms | 1.759 ms | **898 ms, 1 POST** |
| Save Mix | No medido completo | 1.526 ms | **mediana 819 ms, n=5** |
| Save Mix, rango completo | — | 1 muestra | **700–926 ms; 5/5 <1 s** |
| Feedback Save / Apply | 3,9 / 3,2 ms | 3,3 / 3,0 ms | **1,0–3,2 ms** |
| Mixer cacheado y listo | 152 / 85 ms | 58 ms | **194–256 ms; n=5** |
| Consultas Mixer al reabrir caché | — | 0 | **0** (heartbeats de actividad separados) |
| Peticiones de guardado por acción | 1 POST + 1 GET | 1 POST + 1 GET | **1 POST; sin GET previo** |

Cinco POST Save: 665, 606, 886, 702 y 777 ms; Owner 18,5–35,3 ms / Engine 4,1–5,4 ms. Apply POST 868 ms; Owner 19,9 ms / Engine 4,6 ms. La confirmación UI se mide desde el clic hasta finalizar el guardado y regresar al listado, no sólo las cabeceras HTTP. Las trece mezclas coinciden con los controles, el resultado sigue indexado y los seis guardados dieron HTTP 200. No se publica p95 con cinco muestras.

La apertura fría de catorce pistas aún alcanzó al menos **90,18 s hasta las últimas cabeceras**; no se confunde con la reapertura cacheada ni se acredita mejora en frío. Continúan las esperas de recuperación/archivado R2 en rutas de preescucha y preparación anterior al DSP. El broker registró unos 424 MiB actuales, presión de caché en su límite y cero OOM; el worker unos 272 MiB. Límites conservados: broker 512 MiB/200 %/128 tareas; worker 6 GiB/600 %, PrivateNetwork y DynamicUser. Aproximadamente 18 GiB libres después de backups/recuperación. No se amplió capacidad.

### Pruebas, activación y rollback de f706

- **Mac: 8 regresiones de guardado + 13 JS PASS**, además de 44 tests/4 subpruebas de gates y R2 PASS. **Linux: 8 nuevas regresiones PASS**. Las 44/4 Linux corresponden a `8f28e2b`, acreditadas en el bloque anterior; no se presentan como una nueva ejecución completa de f706.
- Nuevas comprobaciones: referencia actual/cambio durante importación, ruta ajena, job desconocido/caducado, symlink, conflicto sin mutar mezclas, respuesta sin rutas privadas, marcador de referencia que impide mezcla local incompatible, un único POST y barrera de persistencia, selector pendiente que bloquea un segundo clic y admite reintento tras cancelación.
- El primer intento de collection Python en los entornos QA no tenía NumPy; se añadieron NumPy/SoundFile únicamente a los venv QA temporales. Un test nuevo detectó que la respuesta pública oculta intencionadamente la referencia; se conservó esa protección y se añadió el marcador booleano. No se modificaron expectativas para exponer rutas.
- Bundle basado en 8f verificado, **3.088 entradas**, sólo tres archivos de producto, tres tests y manifiesto. SHA del código base cotejado con Git antes de sustituir archivos. Primer intento de activación falló porque el manifiesto se había dejado 0400; rollback automático a 8f conservó datos. Se corrigieron únicamente los permisos del candidato y se verificó todo su inventario como usuario sin privilegios antes de reactivar.
- La sonda de salud usa `/healthz`, Host aprobado y sin cabeceras Forwarded; el boundary rechaza correctamente una sonda con Host incorrecto o Forwarded. Activación final con backup consistente de SQLite y 3.865 JSON, cero reservas previas, portal/broker coordinados y salud 200.
- Rollback inmediato privado a **8f28e2b**, preparado/compilado: cerrar por Owner y confirmar cero reservas/cgroups; verificar inventario del bundle; restaurar sólo los tres archivos JM de configuración respaldados; reiniciar coordinadamente broker/portal y comprobar `/healthz` con Host aprobado. No restaurar SQLite antiguas ni borrar R2. Se ha ejercitado la reversión automática durante el fallo de permisos, sin pérdida de datos.
- La aceptación funcional de mezcla y descarga real queda acreditada; **la certificación global de rendimiento sigue incompleta** por la carga fría R2 y el inicio real de preparación >500 ms. Siguiente punto exacto: acotar hidratación/archivado a los medios de cada petición de preescucha y revisar el trabajo previo a local-plan, con gates/receipts intactos; no repetir esta mezcla, importaciones ni pruebas de paridad.


Cierre final generación 50 confirmado tanto en la página HTTPS («Editor session closed safely. Saved projects preserved.») como en el ledger: stopped, MainPID 0, cgroup ausente y cero reservas activas. El checkpoint dejó cero archivos audiovisuales gestionados locales y cero `.r2-download-*`; catálogo final conserva el recibo de 3.302.921 bytes/SHA f016ec232833…. El manifiesto original sigue idéntico, sus trece mezclas/dos resultados están intactos y Resume latest vuelve al concierto original. La copia y su MP3 permanecen conservados para aceptación. Evidencia: [cierre final](evidence/20261212/brave-f706-close.json).


## 13/12: recuperación fría y eliminación del I/O ajeno a Music

Tras encontrar la VM detenida se arrancó la misma instancia con la autorización vigente, sin cambiar autoapagado, infraestructura ni recursos. El arranque recuperó las reservas anteriores por su mecanismo existente. Quedaban 131 medios temporales de la sesión interrumpida: se admitió y cerró la generación 52 por la sesión Google real y el canal Owner; el checkpoint confirmó cero medios gestionados locales y cero temporales antes de medir. No se retiró ningún archivo manualmente.

**e509b15** elimina un segundo barrido de permisos del catálogo completo en cada `media_owner(hydrate)`. El adaptador R2 existente ya asigna el UID/GID del root privado a cada archivo restaurado y sus padres. Se conserva el FD autenticado, Owner/generación/cgroup, lock por Owner y comprobación de UID del runtime. Regresión RED/GREEN: el broker antiguo también reasignaba permisos a un resultado independiente de la petición; el nuevo sólo restaura los permisos necesarios. **48 tests PASS en Mac y Linux**, incluyendo recuperación de permisos, aislamiento, IPC y cierre. No se alteró el adaptador S3 ni se eliminó la validación de recibos/catálogo. La prueba real de generación 53 recuperó catorce pistas por HTTP200 y dejó el Mixer listo en **80,163 s**: corrección válida, mejora insuficiente por sí sola.

**0297cb5** acota los dos gates a la carpeta registrada del job Music y sus referencias explícitas, sin recuperar adicionalmente el proyecto de vídeo `@active`. No es una excepción para rutas de vídeo: una regresión recupera una pista fría del job mientras el vídeo activo incompleto sigue dando 503 de forma segura. `POST /session/<id>/songs` guarda límites/selección y `GET /session/<id>/local-plan` construye el plan validado desde metadatos; se excluyen de hidratación/archivado audiovisual, manteniendo validación de canciones/ventanas, sesión Google, CSRF, Owner, generación y pins. No se abrieron nuevas rutas. El plan está **validado**, no se ha añadido una firma criptográfica; se precisa así la expresión «plan firmado» usada en el aviso previo de coordinación.

- **62 tests y 4 subpruebas PASS en Mac y Linux** para ambos gates, ciclo R2 y autorización IPC. Comando: `TMPDIR=/private/tmp <python-qa> -m pytest -q tests/test_r2_draft_gateway.py tests/test_r2_workspace_lifecycle.py tests/test_native_owner_workspace_gate.py tests/test_r2_owner_ipc.py` (Linux usa el entorno QA aislado y PYTHONPATH del candidato). Se conserva el rechazo de anónimo, CSRF inválido, rutas ajenas, fuentes ausentes y generación incorrecta.
- Activación coordinada exclusivamente JM, después del cierre Owner gen53 y cero reservas; inventario de **3.088 entradas** verificado íntegramente como usuario sin privilegios. Cambian dos gates, dos tests y manifiesto; Engine API/renderer/Mixer/Companion siguen fijados. Backup consistente adicional de cinco SQLite/configuración y cuatro metadatos actuales críticos, sobre el respaldo completo anterior.
- Generación 54: Brave habitual, sesión Google existente y mismo concierto/copia; **cero medios locales antes de la reapertura**, sin importar/detectar/mezclar/renderizar otra vez. Catorce pistas HTTP200 y controles exactamente iguales a lo guardado. Mixer frío listo en **44,041 s**, frente a 80,163 s de e509 en estas dos muestras individuales. No se publica p95 ni se presenta como benchmark estadístico controlado.

| Medición real | Antes | 0297cb5 |
|---|---:|---:|
| Mixer frío listo, n=1 por candidato | e509: 80.163 ms | **44.041 ms** |
| Owner de peticiones de pista, mediana de 14 | e509: 15.441 ms | **2.546 ms** |
| POST songs, fetch de petición | 8f: 12.011 ms | **736 ms** |
| Owner / Engine del POST songs | 10.360 / 7,0 ms | **28,2 / 5,6 ms** |
| GET local-plan, fetch de petición | 8f: 5.517 ms | **617 ms** |
| Owner / Engine del GET local-plan | 4.883 / 17,0 ms | **17,8 / 3,8 ms** |

Las dos últimas operaciones se midieron mediante las funciones API reales dentro de la página autenticada, con la misma selección guardada: son comprobaciones de preflight, **no una nueva pulsación Export ni un nuevo render**. Incluyendo lectura JSON, songs tardó **1.041,7 ms** y local-plan **617,9 ms**. Plan: catorce pistas y pins Mixer/adaptador coincidentes. La evidencia de mezcla/DSP/descarga mediante botones reales corresponde a 8f; el código DSP y la interfaz de exportación no cambiaron.

El cliente recuperó el MP3 existente por su función de descarga HTTPS en **8.129 ms**, 3.302.921 bytes y SHA **f016ec23283322a12db18761301f35bed155bfdaa958ed7f5bcb46ffe7f1eb7b**, idéntico al archivo ya descargado y decodificado. Es recuperación después de la apertura fría, no una segunda muestra del MP3 en aislamiento frío. No hubo petición de render ni transferencia de originales. Trece mezclas y un resultado de QA conservados; cero errores HTTP en esta ejecución. [Evidencia e509](evidence/20261212/brave-e509-cold-20261213.json), [evidencia 0297](evidence/20261212/brave-0297-cold-20261213.json).

El guardado del JSON de evidencias agotó una llamada de control nativo; el archivo se comprobó después íntegro en disco y se recuperó el control para cerrar. No se atribuye ese timeout a Montara. Gen54 terminó por el canal Owner: confirmación visual de cierre seguro, ledger stopped/PID0/cgroup ausente, cero reservas, cero medios gestionados locales y cero temporales R2. Original idéntico con trece mezclas/dos resultados; Resume latest vuelve al original. [Cierre final 0297](evidence/20261212/brave-0297-close-20261213.json).

Rollback inmediato a **e509b15** preparado/compilado con gate de cero reservas, inventario y restauración exclusiva de las tres configuraciones JM; no toca SQLite ni objetos R2. También siguen disponibles las reversiones compatibles a f706/8f. Salud local y HTTPS público 200/TLS verificado; unos 18 GiB libres. Broker 512 MiB/200 %/128 tareas; PrivateNetwork/DynamicUser intactos; cero OOM y presión de caché observada, sin aumentar recursos.

**Cierre funcional de esta ruta: PASS real. Rendimiento global: parcial.** Se mantienen los tiempos Save/Apply/cache acreditados de f706, cuyo código cliente/handler continúa vigente. La primera carga sigue tardando 44 s y no se ha certificado actividad real del render <500 ms con el nuevo candidato. No se repitió un render costoso únicamente para medir esa meta. Punto de continuación: perfilar la validación del catálogo y la recuperación R2 aún presentes en peticiones de preescucha, conservando todos sus controles; comparar la preparación completa en una futura exportación necesaria. No se modificaron MAIN, FER, Core, Golden References, VFR ni Companion.

No se obtuvo un desglose nuevo fiable DNS/TLS ni un perfil CPU del DSP durante el render visual de Brave; la muestra CPU/RSS del ensayo API está identificada por separado y no se extrapola a esa aceptación. No se declara certificación estadística global ni aceptación humana nueva.
