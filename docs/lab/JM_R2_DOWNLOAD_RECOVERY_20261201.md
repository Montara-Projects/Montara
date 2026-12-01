# LAB-JM — recuperación de descarga R2, 01/12/2026

## Diagnóstico demostrado
Base pública 2033397 / Engine e8d50a4 / Mixer f15ff91. Proyecto QA y objeto originales reutilizados; no nueva importación ni render.

1. Los bytes y mtime_ns se recuperaban correctamente, pero `download_file` usa temporales root-owned 0600. La hidratación previa al arranque no entregaba la propiedad al UID del StateDirectory. Si systemd reutiliza ese UID, no recorre de nuevo el árbol para chown. El nuevo worker puede clasificar como inválido un vídeo que no puede leer y dejar fases stale; una hidratación HTTP posterior llega demasiado tarde para esa carga inicial.
2. Engine `/wizard/result` usaba exclusivamente el resultado de `_project_wizard_status` al estar idle. Las fases stale ocultaban un export terminado cuyo manifiesto y MP4 seguían íntegros. Resultado: 404 `No exported video yet`, aunque R2 conservaba exactamente el archivo requerido.
3. Diferencia con aceptación anterior: el harness aislado no ejercitaba necesariamente reutilización del UID del launcher público y el caso Stage previo no certificaba este recorrido público frío. Push frío ya aprobado no cubría esta regresión.

**RED/GREEN real de permisos:** mismo vídeo descargado desde R2, SHA íntegro en ambos casos; antes UID del archivo 0 y ffprobe bajo UID Owner falla (exit 1); después UID coincide con Owner y ffprobe pasa (exit 0). No se usa el MP4 de referencia QA como origen ni se modifican originales.

## Corrección mínima
- Montara `55dc7c2` + `bbed608`: `urano/r2_private_s3.py` restaura propiedad de medios y padres dentro de la raíz privada validada, después de SHA/mtime y antes de construir la app. Sin permisos globales, seguir enlaces ni credenciales en worker.
- Engine `f1814f2` + `cac3f6e`, hijo directo de e8d50a4: el handler idle reutiliza `_latest_media_result` del mismo proyecto y su manifiesto persistido. Sirve el MP4 real por el handler normal con Range; no modifica fases stale, no inicia render, no toma jobs de otro proyecto ni fabrica una respuesta.
- Caso activo sigue devolviendo 404 en vez de servir silenciosamente un render anterior; sin archivo válido también sigue 404.
- Cambios Engine en su propio repositorio/worktree; Montara mueve explícitamente el gitlink. No modificación del submódulo en sitio ni de bundles publicados.

## Referencias FER y repositorio
Se consultaron commits y PR recientes en `Montara-Projects/Montara`, issue #216 y HEAD oficial 7113fd2. `7113fd2801558cc31bf9b2c1bfab360c7faa40ca` reconcilia ingest/reanudación de navegador; `3427912fbc9fe0a25df6ec7c6b28a627f6d35584` reutiliza recuperación local validada de Companion. No reparan el handler ni la propiedad de archivos R2; no se mezclaron ramas ni se cambió Companion. El remote personal redirige al repositorio oficial; publicación contrastada con la organización.

## Pruebas focales
- Regresión de manifiesto: Engine e8d50a4 **1 FAIL / 3 PASS**; candidato cac3f6e **5 PASS Linux**, incluyendo proyecto reabierto stale, export ausente, render activo y captions previos.
- Montara **32 PASS Mac** (storage/lifecycle/Owner); candidato empaquetado **20 PASS Linux** de storage y lifecycle.
- OpenCV no está instalado en el entorno Mac ligero de tests; Engine se valida con sus dependencias Linux existentes. No instalación global ni omisión de tests.
- `permission-regression.json` privado: RED/GREEN con R2 y UID real, no sólo mock unitario.
- El preflight detectó una ruta de ensamblado incorrecta en un candidato no activado; se reconstruyó un nuevo par de bundles y se ejecutaron los cinco tests sobre la ubicación Engine efectiva antes de cualquier activación.

## Activación y seguridad
Cierre mediante sesión/CSRF/canal Owner existentes. Una respuesta 503 por agotarse el plazo del cierre NO libera la sesión: se espera la confirmación del ledger del broker mientras éste verifica y archiva medios. No se editan estados manualmente ni se detiene el broker en mitad del checkpoint. Backup SQLite mediante backup/integrity_check y snapshot de metadatos/configuración una vez sin writers.

El despliegue mantiene 512 MiB/CPU200%/128 del broker, ReadWritePaths exactas JM, PrivateNetwork y DynamicUser. Engine/Mixer de otros entornos, MAIN, FER, staging236, Companion y Core415 quedan fuera. Rollback conserva 2033397/e8d50a4 y 6535009 con R2; nunca VM-only. El rollback anterior conserva datos remotos pero reproduce el 404 conocido: no se declara como corrección funcional de este fallo.

## Aceptación pública — PASS
Candidato realmente activo **5c959545e76e5f0eb65b673b394af9536be21e30**, Engine **cac3f6e4782e43be11aff275fcec80c14641f565**, Mixer f15ff91. Bundle/launcher final con vínculo Engine validado por samefile y arranque/cierre real previo. URL pública JM: https://montara-lab-jm.memoriainvalida001.workers.dev/.

| Comprobación | Resultado real |
|---|---|
| Inicio frío, sin medios locales | PASS |
| Objeto y catálogo existentes en R2 | PASS |
| Nueva generación y Engine efectivo | PASS: montaje del proceso coincide con bundle cac3f6e |
| Cortes, encuadres y ajustes | PASS: artefactos/editor-state y campos inputs/settings/stages idénticos |
| Descarga HTTPS normal por gateway Owner | **HTTP 200**, **26.037.530 bytes** |
| SHA original y recuperado | **949376360432102e096b622007d42aff2c967111fa5fd8c30b04c6649f0d74ab**, idénticos |
| Tiempo ensure→reapertura→descarga | **7,90 s** |
| Vídeo y audio | H.264 1920×1080 + AAC; **12,000000 s**, decode completo sin errores |
| Nuevos renders | **0**; sólo ensure, projects/open, GET result y close |
| Cierre posterior | HTTP 200, ledger stopped y cgroup vacío |
| Copias audiovisuales locales posteriores | **0** en workspace QA |
| Catálogo/objeto remoto posterior | Conservados e íntegros |
| Liberación observada en filesystem al cerrar | **34.820.096 bytes / 33,207 MiB** |
| Tamaño lógico de copias de trabajo retiradas | 34.792.823 bytes; no confundir con bloques liberados |
| Espacio libre final | **42.216.349.696 bytes / 39,317 GiB** |

Prueba sobre la sesión técnica QA autorizada existente, renovada mediante SessionStore; **no nuevo E2E Google ni aceptación humana Brave**. El MP4 de referencia QA no se abrió ni se utilizó como fuente: se exigió cero medios locales, se recuperó por R2, se descargó por el endpoint normal y se comparó con el SHA previamente registrado. La copia temporal de verificación/decodificación se retiró al terminar; originales del Mac y objeto R2 no se alteraron.

Cuotas comprobadas en el runtime: broker MemoryMax=536870912, CPUQuotaPerSecUSec=2s, TasksMax=128 y ProtectSystem=strict. Worker PrivateNetwork=yes / DynamicUser=yes, sin AWS/R2 en su entorno. Se conservan permisos exactos JM, credencial host y controles Owner/CSRF/proyecto/generación; no ampliación de CORS o acceso público al bucket.

La edición QA no tenía captions aplicados: editor_state y artefactos existentes se compararon sin inventar una nueva prueba de captions. Las marcas stale históricas no se fuerzan a done: se recupera el último export completado real, manteniendo intactas las ediciones.

Evidencia sanitizada: `docs/lab/evidence/JM_R2_DOWNLOAD_RECOVERY_20261201.json`. Informes, backup consistente SQLite/configuración y hashes de metadatos privados permanecen en el host. Rollback compatible R2 previo preservado; no regreso a VM-only.

No se declara estable sin aceptación personal desde Brave.

Preflight de runtime: el primer bundle de reparación no arrancó porque conservaba el enlace `engine` al bundle e8d50a4. El guard de relación JM/Engine lo rechazó antes de abrir la edición. El broker confirmó el worker detenido; se volvió al candidato R2 anterior y se preparó un nuevo bundle, sin alterar el inmutable publicado. El ensamblado definitivo exige `samefile(JM/engine, Engine/engine)` y arranque real antes de activación pública. No se desactiva el guard.

## Incidencias y límites operativos
- El primer fallo de arranque dejó copias hidratadas pero no inició el editor; se volvió a retirar ese scratch mediante ensure/close autenticados antes de repetir el caso frío. Sin borrado manual de medios ni retoques de estado para obtener PASS.
- El driver intentó leer MONTARA_ENGINE_SHA desde `/proc/PID/environ`, que refleja el entorno inicial y no el setenv posterior del proceso. Se sustituyó por la comprobación más directa del inode del Engine realmente montado en el worker; no se eliminó la comprobación de versión.
- Cierre con cientos de imágenes pequeñas: el endpoint puede agotar su plazo mientras el broker sigue archivando/verificando. Se esperó confirmación real antes de detener el broker; no se aumentó indiscriminadamente el timeout del producto. Mejorar la UX de cierre largo queda fuera de esta reparación.
- La intervención superó la ventana orientativa de 20 minutos por ese cierre verificado y la corrección del empaquetado/driver. Se mantuvo el alcance focal, sin repetir renders ni baterías completas.
