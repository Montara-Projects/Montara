# JM — activación 9fe8690 y certificación de concierto, 12/12/2026

## Alcance y versiones

Sólo LAB-JM. Se activó el bundle inmutable `9fe8690140676934441062bffc53174c6803cbc3`, seguido de las correcciones focalizadas `6f32cb36babea33ae0e208626021d005f3785dac` y **`8f28e2bc08d0957fc384d7d1e1c1681a097c56e1`, actualmente activo**. Portal y broker tienen el mismo WorkingDirectory y Health local 200. La entrada HTTPS anónima redirige a autenticación (302); Brave habitual abrió el editor con su sesión Google existente.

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
- Plan, ganancias, panorama, EQ, FX y recibo firmado aceptados. El servidor reutilizó el MP3 local: descarga idéntica, SHA `9fb4fd70d86d745222a1b3873bcb0aa1571e4505435c0b93e22e533fad6622dd`. **Cero POST de rangos originales, cero bytes de originales transferidos** y ninguna carpeta de rangos en la copia. Sólo viajó el MP3 terminado hacia JM/R2.
- ffprobe: MP3 estéreo, 44.100 Hz, **82,500 s**. Decodificación completa FFmpeg exit 0. La primera petición del driver omitió Range y fue correctamente rechazada 416; se completó el resultado existente con dos rangos válidos, sin modificar controles ni repetir la mezcla.
- R2 confirmó el mismo SHA/tamaño y se verificó una lectura completa. Después del cierre, cero medios audiovisuales gestionados permanecían locales. Las trece mezclas siguen en los metadatos privados y el manifiesto del concierto original permanece idéntico con sus dos resultados.
- El GET Session terminal todavía archivaba las rutas de preescucha existentes: se midieron 5.273 ms en Owner con Engine 3,7 ms. Regresión RED (503 al rechazar ese archivo redundante) y GREEN con `8f28e2b`: se excluye únicamente ese sondeo de metadatos del archivado; uploads, resultados reales y barrera de cierre mantienen verificación R2.
- Generación 48, runtime **8f28e2b**: reapertura y cinco GET terminales reales por HTTPS, Owner 16,5–21,1 ms y Engine 3,7–6,3 ms. Latencia total mediana **1.154 ms**, rango **944–1.552 ms**; la diferencia restante está fuera del worker y no justifica ampliar CPU. Recuperación fría del mismo MP3 por dos rangos HTTPS, SHA idéntico y **ningún render nuevo**.
- Generaciones 45–48 en stopped; PID 0/cgroups ausentes y cero reservas pendientes. La copia de QA queda conservada y fechada por detrás de la fuente para que Resume latest vuelva al concierto original; no se borra ningún proyecto ni resultado.
- Se detectó un temporal de descarga R2 interrumpida de 73.206.150 bytes fuera del catálogo de archivos locales gestionados. Coincidía con un recibo existente: se verificó otra lectura completa desde R2, SHA/tamaño, inode/mtime sin cambios, ausencia de descriptores abiertos y Owner inactivo. Sólo entonces se retiró ese duplicado temporal y su directorio vacío, archivo por archivo; cero temporales de esa operación al final. No se retiró ningún proyecto, original ni resultado permanente. Revisar el drenaje de descargas R2 durante futuras sustituciones del broker; no se implementó una nueva política de limpieza.

## Recursos, reversión y límite de aceptación

Broker conserva MemoryMax 512 MiB, CPUQuota 200 % y TasksMax 128. Se observaron unos 64 MiB anónimos y 436 MiB de caché de archivos; `memory.events` registró presión en el límite, cero OOM y cero procesos eliminados. No se amplió CPU/RAM. Aproximadamente 20 GiB libres; worker conserva PrivateNetwork y DynamicUser, sin credenciales S3.

Los backups privados contienen configuración anterior, SQLite y metadatos. Reversión inmediata preparada y compilada: cerrar por Owner y confirmar cero reservas/cgroups; ejecutar el procedimiento privado que verifica inventario y restaura sólo los tres archivos de configuración JM al bundle **6f32cb3**, daemon-reload y arranque coordinado broker/portal. El perfil Companion es el mismo. No restaurar una SQLite antigua ni borrar objetos R2. También se conservan los bundles 9fe/a49 y el respaldo del mapa de perfiles. No se ejecutó una reversión de runtime como prueba nueva.

El control nativo de Brave perdió el foco mientras el propietario usaba otras ventanas. Tras reservar un tramo exclusivo, la herramienta falló por límite de rondas y se reinició; una llamada tardó 295 s. No se atribuye este fallo a Montara. Se suspendió el teclado para respetar el uso exclusivo de la pestaña Montara. **Render, progreso y descarga desde Brave, distribución de latencias y certificación general siguen pendientes**; una comprobación por API con fuentes reales se documentará separadamente.
