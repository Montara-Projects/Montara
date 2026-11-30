# LAB-JM — canal Owner IPC y R2 host

## Resultado y alcance
Candidato **9103faa + 5eee888**, rama `feat/jm-r2-private-media-20261130`, continuación de d41aa8d/88953a0. **Canal validado en QA Linux con worker systemd real aislado y R2 real.** No activado en portal/broker públicos. Público conserva 99db0ed, Engine e8d50a4 y Mixer f15ff91.

No nuevos servicios persistentes, bases de datos, clientes OAuth o tokens. Se reutilizan el socket Owner, el dispatcher del broker, SessionStore/CSRF, el registro Owner/workspace, ledger/generación, verificación de cgroup/PID/UID y el FD HTTP privado. Los procesos y sockets transitorios de aceptación no son un segundo sistema de producto.

## Contrato y conexión
- `media_owner`: esquema exacto session/csrf/project_id/generation/action/references. Solo hydrate/archive, máximo 32 referencias de 512 caracteres y frame 16 KiB. Sin bucket, claves S3, URL remota, owner declarado o unidad systemd del navegador.
- Peer UID del servicio web verificado antes de leer el frame. Broker vuelve a verificar sesión vigente, CSRF y propiedad con SQLite read-only, luego generation/ledger y worker real mediante la concesión FD existente.
- Raíz derivada solo de owner_state_directory; catálogo ligado al workspace. Rutas exteriores, symlinks, claves manipuladas, referencias no audiovisuales y generaciones antiguas se rechazan.
- R2 y su credencial permanecen exclusivamente en el broker host jmlab. Factory root-owned privado, bucket piloto exacto y permisos 0400/0600; flag operador `--r2-private-config` solo jmlab. Configuración privada instalada y ejercitada por el broker QA host; flags de los servicios públicos SIN cambiar.
- Portal opt-in `MONTARA_R2_OWNER_IPC=reviewed-opt-in`, solo jmlab: hidratación antes de la conexión al worker/guard, archivado de medios finalizados devueltos por operaciones y del resultado Stage/Push. No convierte cada GET de proyecto en una subida R2. Copia ya registrada evita transferencia redundante.
- Los medios recuperados reciben UID/GID del DynamicUser independientemente verificado. No se entregan credenciales del bucket ni sesiones Google al worker. `PrivateNetwork=yes` y `DynamicUser=yes` se conservan.
- Cierre utiliza el checkpoint previo únicamente tras la prueba OS de cgroup vacío y antes de liberar el ledger. Cloud SDK errors se normalizan sin URLs firmadas/secretos; fallo de archivado conserva stopping y copias locales, no éxito ficticio ni caída del listener.

## Evidencias reales
Prueba explícita `tests/e2e_r2_owner_ipc_linux.py` y fixture disposable `tests/r2_ipc_worker_fixture.py`:
1. Root QA usa el dispatcher existente y configuración S3 host. Cliente web de prueba se ejecuta mediante nuevo exec no privilegiado, sin heredar memoria del cliente S3 del broker.
2. Worker transitorio con el perfil systemd existente: PrivateNetwork/DynamicUser reales leídos de systemctl; socket privado y PID/UID reales verificados por open_verified_editor_socket.
3. Un fragmento audiovisual derivado de material autorizado AMEHC se recupera por IPC; worker aislado lo procesa con FFmpeg, broker archiva el MP4 y el cliente descarga por el FD HTTP privado.
4. Resultado **838.626 bytes**, SHA identificativo `04c46b7fdf75d4582a8f60ae7ab701ab8ebc8b60e5bc92378034b032af83efc9`; ffprobe y decode completo PASS. Original externo no modificado.
5. Otro Owner, generación anterior y ruta /etc/passwd: rechazados antes de almacenamiento autorizado.
6. Worker sin claves AWS/R2 en entorno y sin permiso de lectura del archivo privado del host: PASS.
7. Fallo FFmpeg provocado y cancelación real del proceso: scratch de operación retirado; posterior procesamiento correcto PASS.
8. close_owner confirmado: cgroup vacío, fuentes/resultados locales ausentes y JSON de cortes/captions idéntico. Objetos de QA retirados y workers QA detenidos. Informes privados retenidos; sin medios de usuarios eliminados.

La prueba usa identidades sintéticas emitidas por el SessionStore real de QA, no nuevo Google Login. El worker fixture procesa medios reales con FFmpeg; **no es el recorrido completo Stage/Push/Mixer ni aceptación visual del editor**. No extrapolar a esos módulos ni a archivos de 38 GB. No se repitieron multipart ni la batería de recuperación fría anterior.

## Regresiones
- Mac: **47 PASS + 38 subtests**, contrato IPC, fences, lifecycle y supervisor relacionados.
- Linux: **27 PASS + 10 subtests**, nuevo IPC/broker y gateway Owner H3 existente.
- Fence final: se valida la selección activa contra la raíz Owner ANTES de recorrer carpetas host; **12 PASS** focales Mac.
- Intento de ejecutar H3 en Mac: 14 fallos de plataforma de sockets Unix/Linux; mismos tests repetidos en Linux PASS, sin skips ni relajar expectativas.
- Harness actualizado para ejecutar cliente limpio tuvo un fallo de imports por namespace al iniciar exec; corregido únicamente en el harness y repetido PASS. Informe anterior y final conservados.

## Operación y rollback
Configuración S3 root-only disponible en JM host. No cambios en args/env/drop-ins de portal/broker públicos; ambos activos, almacenamiento final **42.83 GiB**. MAIN/FER/Companion/Core #415 intactos.
Rollback QA ejercitado: cierre/detención de worker transitorio, verificación de cgroup vacío y retirada solo de objetos propios de QA; servicios originales nunca sustituidos. El token existente no se rota ni revoca.

Antes de activación pública: candidato inmutable completo y backup de configs; cero trabajos o cierre Owner confirmado; activar de forma coordinada el flag IPC del portal y factory del broker. Revertir flags no debe dejar proyectos exclusivamente R2 bajo código VM sin hidratación: conservar el controlador R2 compatible o restaurar previamente los medios necesarios con capacidad verificada. No borrar catálogo ni referencias durante rollback.

## Pendiente y punto de continuación
El objetivo del canal broker↔worker queda validado de forma aislada. La habilitación pública sigue fuera de esta aceptación: falta E2E autenticado del editor real, candidato/rollback de runtime y medir concurrencia/latencia del listener síncrono con operaciones S3 largas. No activar cargas grandes basándose solo en el fragmento QA. Los hooks no equivalen a despliegue en el servicio público.
