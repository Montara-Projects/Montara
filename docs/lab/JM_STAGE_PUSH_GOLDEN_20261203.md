# LAB-JM — bloque E y recuperación de la referencia Stage + Push

Fecha: 03/12/2026, Europe/Berlin. **PASS funcional del bloque E** para los
proyectos existentes y la combinación siguiente. A–D están aceptados por el
propietario; esta comprobación reutiliza sus pruebas humanas y los ensayos
anteriores de recuperación fría, sin repetir importaciones, sync ni renders.

## Combinación exacta conservada

| Componente | Versión |
|---|---|
| Montara desplegado | `19b7c9855a2af81900f6900b12ce1a375c556d6f` |
| Engine API/editor | `83e7088d40631db5cfb15c4933ad85800f7a330d` |
| Mixer | `f15ff91c1b80fc5f157099dcd9451d958d553ae6` |
| Companion Mac | `0.6.16`, perfil existente exclusivo del origen LAB-JM |
| Renderer nativo aprobado | `5e8e4f3c4061684b605db5621edc8147ae877d16` |
| Worker comprobado | Generación 30; Python 3.11.18; DynamicUser/PrivateNetwork |
| Esquema del proof original | AST Python 3.12; normalización compatible verificada en 19b7c98 |
| Referencia Git | `reference/jm-stage-push-2026-12-03`, fijada al Montara desplegado |

El manifiesto efectivo coincide con los gitlinks Engine/Mixer del commit.
Inventario inmutable: **3.076 entradas verificadas**. SHA-256 de
`release-files.sha256.json`:
`3b36d5c0614579a86bbca9d99dd626c012cf2ca7c3145405d35cf304e51e16c6`.
No se ha construido ni desplegado otra versión durante E.

## Evidencia nueva y evidencia reutilizada

| Comprobación | Resultado y evidencia |
|---|---|
| Abrir Stage existente | PASS: Projects/open, review, timeline y editor real por API pública autenticada |
| Receta de Stage/Companion | PASS: 15 tomas, renderer 5e8e4f3; salud Companion 0.6.16/FFmpeg OK bajo el origen JM |
| Edición Stage | PASS: seis archivos de proyecto/edición idénticos antes/después; cámaras, cortes, offsets y curvas preservados |
| Resultado Stage existente | PASS: archivo nativo, descarga humana Brave y nueva descarga HTTP de Companion con igual tamaño/SHA |
| Abrir Push existente | PASS: 6 cámaras, 21 tomas; review/timeline/shot/compose disponibles |
| Captions Push | PASS: documento completo de 55 cues idéntico al archivo guardado; 60 metadatos protegidos sin cambios |
| Resultado Push existente | PASS: descarga por gateway público, igual al SHA del catálogo R2 y al MP4 Mac de referencia |
| Ausencia de trabajo nuevo | PASS: cero órdenes de render en el driver y logs del worker; ningún job nuevo en Companion |
| Conservación de entorno | PASS: sin cambios de código/runtime, UI/player, Companion ni otros laboratorios |

El driver privado hizo **17 peticiones públicas, todas HTTP200**, usando la
sesión operacional Owner existente y las rutas reales gateway/broker/worker.
No usó otro backend ni un worker simulado. Sólo escribió mediante la operación
normal de abrir proyectos existentes; dejó **Stage** activo, fase guardada Result.
Los proyectos, los medios y las identidades privadas no se publican.

No se repitieron las pruebas humanas de Google/Brave aceptadas en A–D. No se
ejecutó una nueva batería E2E general de Linux. Reutilizados: reproducción/edición
Brave del bloque C, regresiones de compatibilidad de D y recuperación fría R2
Push de G13. Son alcances separados, no pruebas nuevas atribuidas a esta fase.

### Archivos finales e integridad

| Resultado | Bytes | Duración y streams | SHA-256 |
|---|---:|---|---|
| Stage definitivo | 192.927.608 | 84,267007 s; H.264 1920×1080, AAC 44.100 Hz estéreo | `cba470d9c9977cc8a0d57d743858535e2aca3293b77af1aeaa98f21f7dc4b6d0` |
| Push existente | 14.760.795 | 35 s; H.264 1080×1920/AAC, ya decodificado en G13 | `ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239` |

Stage: ffprobe y decodificación completa de ambos streams con `ffmpeg -v error
-xerror … -map 0:v:0 -map 0:a:0 -f null -` terminaron correctamente en Mac.
Su manifiesto nativo conserva 15 segmentos y dos originales verificados, sin
fuentes `.small`. Los segmentos coinciden con la receta servida después de
materializar el valor predeterminado documentado `playback_speed=1.0`; ésa es la
única diferencia estructural, presente en once segmentos sin velocidad explícita.
No se alteraron parámetros para obtener la coincidencia.

La comprobación inicial de captions esperaba el recuento 18 del informe histórico
y falló. La inspección demostró que API y archivo guardado contenían **55 cues
idénticos**, con tiempos 1,0–34,35 s, y que ningún metadato había cambiado. Se
verificó el documento completo y su hash; no se redujeron ni modificaron cues.
No usar la cifra histórica 18 como contrato del documento de captions actual.

## Almacenamiento: distinción necesaria

- **Stage definitivo:** recuperado del servicio Companion y conservado en su
  carpeta autorizada del Mac, además de la descarga del propietario. Ese hash
  **no figura en el catálogo R2 del workspace**. El PASS de recuperación de este
  MP4 es local/nativo; no se declara un archivado R2 de Stage que no existe.
- **Push definitivo:** su hash/tamaño constan en el catálogo privado R2 y la
  descarga actual por el gateway coincide. La prueba previa G13 certificó cierre
  con cero medios locales y reapertura fría sin nuevo render; se reutiliza.
- Los metadatos y medios privados de proyectos siguen bajo el ciclo R2 existente.
  E no volvió a cerrar el worker ni a evacuar sus medios para repetir ese ensayo.

## Recuperación normal

1. Abrir la URL pública LAB-JM con una cuenta autorizada y abrir Your Projects.
2. Elegir el proyecto existente. No crear otro, importar ni sincronizar de nuevo.
3. Para Stage, mantener Companion y la carpeta local del proyecto disponibles.
   En el mismo Mac/perfil aceptado, recuperar Result y descargar el vídeo nativo
   existente. Si la carpeta/disco no está disponible, reconectarlo: no renderizar
   con un proxy ni reinstalar otro renderer como alternativa silenciosa.
4. Para Push, recuperar Result por las rutas privadas normales; el broker
   recupera los bytes registrados desde R2 cuando sean necesarios.
5. Comparar el SHA con la tabla anterior. Si no coincide, conservar ambos archivos
   y diagnosticar antes de sobrescribir, borrar o repetir el render.

## Recuperación operativa de la versión

1. Conservar los bundles inmutables del Montara/Engine fijados arriba, su proof,
   inventarios y los backups consistentes de configuración/SQLite. Los ficheros
   privados y credenciales permanecen fuera de Git; S3 sólo en el broker host.
2. Antes de restaurar, comprobar Owners y trabajos activos. Guardar/checkpoint
   mediante el cierre autenticado que confirma el broker; nunca detener un
   worker de usuario a la fuerza. Realizar un nuevo backup consistente.
3. Restaurar coordinadamente **sólo portal/broker JM** a los bundles exactos y
   configuración retenida de 19b7c98. Verificar inventario, manifiesto y proof
   con el intérprete efectivo 3.11, no sólo con el Python de build.
4. Mantener los catálogos/metadatos y objetos R2 actuales; un rollback de código
   no autoriza restaurar una base vieja sobre proyectos posteriores. No volver
   a versiones pre-R2. Mantener DynamicUser/PrivateNetwork y presupuestos broker
   512 MiB / CPU200% / Tasks128. No tocar servicios ajenos.
5. Comprobar salud y pines efectivos, abrir ambos proyectos y descargar los
   archivos existentes con los SHA anteriores, sin volver a renderizar.
6. Si el bundle debe reconstruirse, usar la referencia Git exacta y los gitlinks
   indicados, el empaquetado/revisión operativa existente y un nuevo directorio
   inmutable. No sustituir archivos dentro del bundle en ejecución ni saltarse
   el manifiesto o el proof. La existencia de fuente Git no sustituye estos gates.

## Límites y backlog no bloqueante

- Captura comparable Save shot/Swap de C4: pendiente; no optimizada durante E.
- Archivado del MP4 **nativo** Stage en R2: no certificado/registrado; no confundir
  con la recuperación funcional local aceptada por el propietario. No se añadió
  una ruta o funcionalidad nueva para hacerlo en esta fase.
- No certifica otro Mac, Windows, todos los navegadores, notarización de paquetes
  ni transcripción completa de canciones con Whisper.

Estado final: JM disponible, Stage activo, **32,67 GiB libres** en la última
medición. Autoapagado existente conservado. No se inicia otra fase.
