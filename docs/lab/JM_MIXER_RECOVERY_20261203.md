# LAB-JM — recuperación de proyectos Music/Mixer

03/12/2026. Rama `feat/jm-r2-private-media-20261130`. Alcance: proyecto de audio existente; sin cambios en Stage, Push, interfaz, Engine, Mixer ni Companion. G14 y su rama de referencia se conservan.

## Hechos comprobados

El GET del proyecto afectado devolvía409. Su registro seguía íntegro en revisión62, con15 fuentes y15 configuraciones. Las fuentes apuntaban a WAV de preescucha de la canción6 de una Session terminada; los15 archivos estaban ausentes y ninguno constaba en el catálogoR2. El manifiesto, metadatos de originales, offsets y análisis de la Session seguían disponibles. Las antiguas subidas completas tampoco estaban en la VM ni en su catálogo.

Se localizaron los15 originales en el Mac mediante el mecanismo existente de Companion y los metadatos de identificación guardados, sin modificarlos ni reinstalar Companion. Se reconstruyó exclusivamente la ventana de preescucha calculada por los helpers existentes: **1507,5–1545,5435736961451 s**, con los offsets, delay/padding, canales y frecuencia originales. Se transfirieron por SSH únicamente los fragmentos necesarios; no las grabaciones completas.

La recuperación produce15 WAV PCMfloat32 de44,1kHz, **100.665.300 bytes**, con duración38,043574s por pista y tolerancia inferior a dos muestras. SHA por archivo y procedencia quedan en evidencias privadas, fuera de Git. No se conoce el hash de los previews históricos desaparecidos: se certifica regeneración desde los originales identificados, no identidad binaria con un archivo perdido. El proyecto y Session originales se copiaron en un directorio privado antes de publicar las preescuchas; sus hashes y los15 controles permanecieron idénticos en revisión62.

## Causa demostrada y límite del diagnóstico histórico

`audio_project_store.AudioProjects.save` guardaba rutas de previews mutables de Session. Preparar otra canción sustituye ese directorio, y la validación de fuentes sólo acepta la canción actual. Por tanto, un proyecto guardado podía perder sus fuentes aunque conservara todos sus ajustes.

Además, `native_owner_web_gateway` archivaba las rutas presentes en la respuesta de Save. Esa respuesta contiene sólo identidad/revisión/resumen; no las fuentes del proyecto. El guardado no verificaba entonces su archivado inmediato enR2.

**No está acreditado qué proceso retiró aquellos archivos históricos.** Son anteriores al ciclo R2 actual y no existen recibos de conservación para ellos. La ausencia de recibos no demuestra que la limpieza R2 los eliminara. No se inventaron recibos ni se relajó el rechazo409 de medios no verificables.

## Corrección

Commit **b3cfa736c709fa913aa10a17f46500fd8e2352d9**:

- `audio_project_store.py`: después de validar permisos, controles y revisión, preserva cada preview autorizado como una subida privada independiente dentro de `Uploads`, usando el contrato existente. Identidad determinista por ruta y SHA; saves repetidos reutilizan contenido verificado. Conserva nombre de pista y claves de controles. Copia temporal privada, comprobación de estabilidad/hash, publicación sin sobrescritura, rechazo de enlaces y limpieza exclusiva de temporales propios. Un fallo de copia no sustituye el manifiesto previo.
- `urano/native_owner_web_gateway.py`: en Save de audio consulta el proyecto realmente guardado por el worker autenticado y archiva sus fuentes mediante el broker/R2 existente antes de confirmar éxito. No utiliza rutas no validadas del POST. Un fallo de nube devuelve503 visible; no confirma un almacenamiento local como durable. El registro puede haberse guardado localmente antes de ese fallo: se conserva para recuperar/reintentar; no se borra ni se presenta el archivado como completado.
- Dos archivos de regresión nuevos, sin nuevas rutas, servicios, tablas, tokens o formatos de proyecto. No se cambia el resolver de permisos ni se autoriza cualquier preview antiguo.

## Pruebas automatizadas

- **43 PASS**: AudioProjects API/store, nueva durabilidad de Session, archivado desde Save, recuperación fría de fuentes, cicloR2, rutas Owner de audio y compatibilidad nativa.
- **20 PASS +30 subtests PASS**: gateway autenticado, Owner, CSRF, rutas y respuestas.
- Casos nuevos: preparar otra canción no invalida el proyecto guardado; mismo contenido no duplica subidas; interrupción conserva el manifiesto anterior; revisión obsoleta rechazada; symlinks rechazados; recuperación desde almacén de prueba; archivado de las fuentes guardadas y error de nube explícito; rechazo antes de llegar al worker sinCSRF.
- Las pruebas con almacén simulado son regresiones unitarias; no se presentan como evidencia de Cloudflare real.
- Comparación RED/GREEN: las dos regresiones nuevas fallan en el bundle G14 anterior y pasan con la corrección. No se aumentaron timeouts ni se omitieron controles.
- Compilación y diff sin errores. Manifest, inventario del bundle y proof nativo comprobados con Python3.11 y3.12. Los archivos de web/app/Engine/Mixer permanecen idénticos a G14.

## Aceptación en el despliegue y recuperación

Activación exclusiva JM completada: **b3cfa736c709fa913aa10a17f46500fd8e2352d9**, EngineAPI **83e7088**, Mixer **f15ff91**, rendererJM **5e8e4f3**, sin sustituir Companion. Bundle inmutable nuevo, proof exacto intacto; cierre de generación30 confirmado por el broker, backup consistente y arranque de generación31. PID/estado de otros servicios protegidos idénticos.

Save del mismo proyecto: **revisión62→63**, mismo identificador,15 controles íntegros y15 fuentes independientes. Respuesta200 sólo después de registrar las15 fuentes en CloudflareR2 real; **100.665.300 bytes** y15SHA contrastados con el catálogo. GET posterior200,15 descargas/hash/decodificación completas PASS. El resolver de G14 anterior también abre el registro63 y valida sus15 subidas: rollback de código compatible con esos datos.

**Recuperación fría PASS:** cierre de generación31 confirmado por el broker, los15 WAV de fuentes guardadas ausentes físicamente en la VM, manifiesto conservado. Reapertura normal de generación32: GET200 del mismo proyecto/revisión63,15 fuentes recuperadas de R2,15 hashes idénticos y decodificación completa de cada WAV PASS. No se procesó otra canción ni se recreó el proyecto.

Se compararon estrictamente también `controls`, `track_types`, `master_path`, nombre, identidad, tipo y fecha de creación: todos iguales a la copia62; sólo cambian las rutas de fuentes hacia subidas durables, la revisión y la fecha del guardado. Los nombres y orden de las15 pistas se conservan. El manifiesto Session permanece byte a byte idéntico. **66 metadatos protegidos G14 idénticos** tras todos los pasos.

Total de aceptación por HTTPS real: **45 descargas completas con SHA y decodificación** (15 antes del cambio,15 después de Save y15 después de recuperar desde R2). Son pruebas técnicas por API de Owner existente, no un nuevo Google Login ni una escucha humana en Brave. PrivateNetwork/DynamicUser, broker512MiB/CPU200%/Tasks128 y ausencia de credenciales S3 en el entorno del worker comprobados. Espacio final **32,30GiB**.

| Comprobación | Resultado |
|---|---|
| Abrir el proyecto existente sin409 | PASS HTTP200 |
| Disponibilidad de15 pistas / reproducción técnica | PASS SHA + decodificación completa |
| Guardar mismo proyecto sin perder ajustes | PASS revisión62→63 |
| Archivado real R2 | PASS15 fuentes /100.665.300bytes |
| Cierre seguro / ausencia de WAV locales | PASS broker confirmó stopped |
| Reabrir en worker nuevo desde R2 | PASS generación32 /mismo registro63 |
| Conservar controles y demás configuración | PASS comparación estricta |
| Conservar G14 / aislamiento / rollback legible | PASS focalizado |
| Nueva prueba visual/escucha en Brave | PENDIENTE; herramienta bloqueada para esa URL |

Antes del cambio, por el gateway público real y una sesión Owner autorizada: GET del proyecto200 en revisión62; **15/15 descargas con SHA y decodificación completa FFmpeg PASS**, sin cambiar controles ni metadatos protegidos G14.

Las evidencias privadas conservan los metadatos antes/después, hashes por fuente, comprobaciones de formato, métricas HTTP y copias consistentes. No se publican rutas, cuentas, nombres de pistas ni credenciales.

## Rollback y límites

Se conserva el bundle G14 **19b7c98**, EngineAPI **83e7088**, Mixer **f15ff91** y rendererJM **5e8e4f3**, además de una copia consistente de las bases y configuración previas a la activación. La reversión de código debe mantener R2 y los datos actuales: **no restaurar una base antigua sobre proyectos que hayan seguido guardándose ni retirar objetos R2**. Las nuevas fuentes son subidas completas normales, legibles por el resolver anterior; no requieren migración inversa. Antes de cualquier rollback: verificar inactividad, cierre Owner reconocido, checkpoint íntegro, cambiar sólo los punteros JM y reabrir con R2 activo.

No se ejecutó una prueba visual nueva de Brave: el control del navegador estaba bloqueado para esa URL. No se declara aceptación humana ni una nueva escucha subjetiva. Sí se comprueba el contrato público que consume la interfaz y la decodificación de todos los WAV. El alcance es este proyecto y guardados futuros con previews disponibles; otros proyectos antiguos sin medios requieren sus originales verificables y no se reparan fabricando archivos ni suprimiendo controles.
