# Candidato R2 LAB-JM — 30/11/2026

Preparación desde 8e4ee34, sin activación pública. Código **7d72f39 + 2033397**. Se preservan la interfaz pública 99db0ed, Engine e8d50a4 y Mixer f15ff91. No renders ni repetición de Stage/Push/Music/Mixer; sin cambios MAIN/FER/Companion/Core415.

## Concurrencia real y cambio
Dos Owners SessionStore distintos y sus workers Montara reales archivan simultáneamente el mismo vídeo TuneUp autorizado en namespaces independientes. Cada archivo: 148.195.805 bytes, SHA `f85dc3b73e4cbd226e989f699fff411c69fb2f9e50c53fb8ad628ab218806e2f`. **18 partes reales R2**, sin throttling ni respuestas S3 simuladas. Un tercer Owner realiza 24 status/GET de su editor; 23 coinciden con peticiones upload_part de ambos Owners. Cierra y reabre su sesión. Identidades sintéticas, no nueva aceptación Google/Brave.

| Medida | Observación |
|---|---:|
| Archivo de ambos Owners, total | 296.391.610 bytes |
| Fase cliente archivo/readback/controles | 21,95 s |
| Caudal agregado de esa fase | 12,88 MiB/s |
| Latencia mediana / máxima de controles | 15,55 / 32,96 ms |
| Cierre / reapertura del tercero, antes de offload de close | 0,200 / 2,648 s |
| CPU broker fase cliente | 6,97 s CPU |
| CPU broker campaña / VM campaña | 31,94 % de un núcleo / 7,11 % |
| RSS broker pico | 138,94 MiB |
| RAM disponible VM mínima | 29,71 GiB |
| Crecimiento filesystem temporal observado | 424,15 MiB |

La campaña real usa 7d72f39. 2033397 aplica la misma cola también a open/ensure/close, porque pueden hidratar/checkpoint R2: no extrapolar las latencias anteriores a esos cierres encolados. Prueba focal de arranque/cierre del bundle final registrada aparte. No es capacidad máxima ni garantía de SLO.

El listener existente conserva 8 admisiones totales. **2 ejecutores de medios, hasta 4 operaciones de medios admitidas (2 ejecutando + 2 en cola), 4 ejecutores de control**. Autenticación/CSRF/Owner/workspace preceden al encolado; generación/worker/referencias se vuelven a validar al ejecutar. Quinta operación de medios devuelve BusyOwner; no cola ilimitada ni fallback local. Inicio/reapertura/cierre R2 también se encolan, status y FD conservan su vía de control. No nueva orden de cancelación: abort de multipart interrumpido y recuperación ya se probaron anteriormente; no se certifica aquí cancelación UI de un archive activo.

## Presupuestos y seguridad
- Se conservan cuotas systemd del worker público (6144 MiB, CPU 100 %, TasksMax 256); campaña aislada usa 3072 MiB/200 %/256 y verifica PrivateNetwork=yes y DynamicUser=yes.
- Preparada configuración del broker con **MemoryMax=512M, CPUQuota=200%, TasksMax=128** usando propiedades existentes. Cuotas preparadas, no impuestas sobre el broker público ni certificadas bajo carga en su cgroup.
- Multipart acotado a chunks de 16 MiB; no carga completa en RAM. Hidratación comprueba tamaño necesario más reserva de 512 MiB. Medición con dos archivos de 141,33 MiB; no certifica cargas concurrentes de 38 GB ni reserva global entre renders externos.
- ProtectSystem=strict se conserva. Para R2 se preparan excepciones ReadWritePaths **exactas** de raíces Owner jmlab existentes, sin habilitar escritura global en /var/lib/private ni otros labs. Regenerar/comprobar la lista privada antes de activar o admitir un Owner nuevo. Sintaxis systemd verificada; no confundirlo con aceptación de runtime bajo esas restricciones.
- S3 permanece sólo en configuración privada del broker. Vendor SDK copiado al bundle sin claves, dependencias verificadas por manifiesto. No nuevos tokens/servicios persistentes/bases de datos.

## Bundle y reversión
Se crean directorios nuevos root-owned, archivos 0444/directorios 0555, nunca se modifica el publicado. Base runtime 99db0ed + delta de objetos Git del commit candidato; overlays de launcher revisados conservados y registrados por SHA. Manifest existente fija Editor/Engine/Mixer/preview 2048 MiB. Un segundo inventario SHA enumera todos los archivos y enlaces; preflight verifica tipo, propiedad, permisos e integridad completos. SDK boto3 1.44.14/botocore 1.44.14 y dependencias se conservan desde el host QA existente.

- Candidato: `jm-2033397e90fe6a4dcd2a2dfe7445060b7817590e`.
- Reversión compatible R2: `jm-653500910f2cc85a036b34c0b31a97441cc39c32`.
- Referencia VM pública conservada: `jm-99db0ede1af5a76884147f9c8631ad9bdb84b5bd`.
- Engine y Mixer se mantienen en e8d50a4/f15ff91 en las tres matrices.
- Se preservan las dependencias de overlays históricos exact-hash; no se sustituyen por una nueva implementación.

**Rollback seguro:** bloquear admisión, cerrar cada Owner por canal autenticado y exigir cgroup vacío + checkpoint confirmado. No editar ledgers manualmente. Respaldar metadatos SQLite mediante mecanismo consistente existente y catálogos/configuración sin secretos en Git. Activar portal/broker juntos con bundle R2 6535009, flag IPC y credencial host existentes; conservar rutas/Owner/generaciones/catálogos. Reabrir y descargar resultados desde R2. La prueba real retiró la copia local, hidrató con el adaptador 6535009 y verificó SHA completo: PASS. Se preparan copias privadas de units y configuraciones candidatas/rollback, sin cargarlas en systemd.

**No volver directamente a VM-only 99db0ed con medios sólo R2.** Para ese retorno hay que restaurar previamente todos los medios necesarios, verificar capacidad y SHA, conservar catálogos y validar lectura completa; si no, detener rollback y conservar controlador R2. La prueba realizada certifica recuperación de datos mediante adaptador anterior, no un cambio público completo portal/broker.

## Limpieza, pruebas y continuación
Cierre A/B confirmado por broker: medios locales ausentes después de readback SHA. Fallo de get_object provocado sobre R2 real: excepción explícita y fuente local conservada. Posterior verificación real y checkpoint retiraron únicamente esa copia QA. Original TuneUp Mac rehasheado idéntico. Objetos R2 propios de QA retirados; metadatos de evidencia conservados. Nunca borrar por HEAD/estado done/antigüedad solamente.

**41 PASS Mac y 41 PASS Linux**, incluidos media queue llena/control disponible, aislamiento Owner, cgroup antes de cleanup, error remoto conserva slot/copia, locks/trabajos persistidos y transporte. Intentos iniciales Linux carecían de pytest/site/source o r2-vendor en PYTHONPATH: corregido sólo entorno aislado de tests. Sin skips ni expectativas debilitadas. En Mac primer intento socket Unix excedía longitud de ruta temporal: repetido con basetemp corto, PASS.

Pendiente de siguiente intervención: actualizar preflight de Owners/espacio/trabajos, backup consistente de metadatos y activación coordinada **sólo JM**, validar gateway real con esas cuotas/ReadWritePaths, aceptación visual y rollback público. No activar basándose sólo en sintaxis de units. Evidencia numérica: `docs/lab/evidence/JM_R2_CANDIDATE_20261130.json`. Informes privados de preparación, hashes y configuración permanecen en host QA; nunca publican credenciales.

## Resultado final de preparación
- Bundle candidato **3.081 archivos/enlaces verificados**, inventario SHA `82154e4cb781c2f598ffb71f9dbce876cd6944d4870730a882421f2389970e7d`.
- Rollback R2 **3.075 archivos/enlaces verificados**, inventario SHA `9391cbdb9ed003569ec0634d544886fad83c6808be5325554e2e706f6305c614`.
- **PASS arranque del launcher inmutable final 2033397**, concesión FD del editor, status y cierre confirmado del worker transitorio; no se utilizó el worker simplificado de aceptación para este smoke. Error inicial del driver (nombre status_owner inexistente) corregido a owner_engine_status; no fallo del producto.
- Ambas configuraciones systemd y manifests verificados; lista final preparada de 28 raíces exactas jmlab. No reinicio/carga de units públicas.
- Portal público PID 1158 y broker PID 687, activos, mismos inicios 17:38:34/17:38:11 UTC y bundle 99db0ed. Libre final **45.117.157.376 bytes / 42,02 GiB**.
- Scripts de construcción/preflight y deltas Git conservados de forma privada en el host de aceptación para reproducir el bundle sin mutar referencias.

Repetición focal final desde el **bundle inmutable 2033397** y su propio r2-vendor: **41/41 Linux PASS**. El primer comando omitió r2-vendor (40 PASS/1 error de dependencia); se corrigió la ruta de ejecución, sin modificar código, expectativas ni bundle. Mac final 2033397: 41/41 PASS.
