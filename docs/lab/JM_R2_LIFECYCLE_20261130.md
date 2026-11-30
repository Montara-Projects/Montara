# R2 / LAB-JM — catálogo, recuperación y cierre seguro

## Corte y versiones
Continuación de 9b3a243/3cb57cc; rama `feat/jm-r2-private-media-20261130`, candidato **d41aa8d**. Público conserva **99db0ed / Engine e8d50a4 / Mixer f15ff91**. No desplegado ni presentado como integración completa.

## Cambios focalizados
- Se reutiliza PrivateR2S3Storage y el workspace UUID existente del broker/Owner. Nuevas claves opacas por workspace y contenido; no mapa por correo ni nuevas bases de datos. Catálogo JSON privado en el StateDirectory existente.
- Catálogo valida propietario/workspace, rutas relativas, SHA, tamaño y clave esperada. Rechaza catálogo de otro Owner, symlinks y rutas externas. Los guardados de cortes/captions/ajustes siguen en sus JSON originales.
- Checkpoint archiva todos los audiovisuales de Uploads, WizardUploads, Projects, Sessions, Music, Mixer, Mastering y Branding. No archiva código/modelos ni elimina JSON/SRT/ediciones. Las referencias symlink de Mixer se conservan y no se siguen.
- Antes de retirar un archivo local: PUT completo, lectura remota íntegra con SHA/tamaño, catálogo atómico, revalidación de inode/tamaño/mtime e inactividad. Locks worker.lock/.pipeline.lock y estados persistidos activos bloquean la limpieza. Error remoto conserva el medio local y no confirma una limpieza.
- Recuperación selecciona proyectos/medios y sigue sus referencias JSON dentro del mismo Owner; verifica capacidad de scratch, SHA y tamaño y publica sin sobrescritura. El guard existente admite un callback opt-in que recupera antes de validar existencia; conserva autenticación y restricciones anteriores.
- El binding nativo puede usar el catálogo antes de cargar last_project_path; las subidas opt-in guardan su referencia en el mismo catálogo. No se habilita por variables del navegador.
- Broker existente: callbacks opt-in únicamente jmlab. Arranque restaura la selección guardada; cierre archiva/retira cache SOLO después de la prueba existente de cgroup vacío y antes de liberar el ledger. Un fallo R2 deja la reserva stopping; nunca anuncia cierre limpio ni interrumpe otro Owner. No se han reparado trabajos antiguos ni cambiado estados reales.

## Límite de seguridad descubierto
Runtime real revisado conserva **PrivateNetwork=yes**. El transporte R2 probado anteriormente en proceso host NO demuestra que el worker pueda salir a Internet. No desactivamos esa protección ni entregamos el token del bucket al DynamicUser.

La solución prevista reutiliza el broker host existente para R2. **Todavía falta conectar el factory/config privado y las solicitudes de hidratación/archivo al canal Owner autenticado existente**, incluyendo generación y selección de medios de cada petición. Los callbacks están implementados y probados por inyección, no configurados en el servicio público. El callback de Gate en proceso host es prueba del seam; para un worker aislado necesita transporte IPC autorizado hacia ese controlador, no credenciales S3 directas.

Por esa razón no se despliega: activar solo el flag R2 haría fallar importaciones o reaperturas; quitar PrivateNetwork o pasar una credencial compartida por bucket degradaría el aislamiento. El almacenamiento VM del público aún no ha sido sustituido. No describir este corte como producción R2 ni como cierre completo de la misión.

## Pruebas ejecutadas
- Mac: **79 PASS + 53 subtests**, transporte, lifecycle, uploads heredados, Owner Gate/binding/worker, broker/policy/supervisor. Incluye orden cgroup-empty→archive→confirm, error de R2 sin liberar Owner, locks activos, JSON rendering protegido, referencias de otro Owner, symlinks y recuperación antes del guard.
- Linux VM: **20 PASS** transporte/workspace/broker del candidato. Sin Chromium, renders pesados ni cambios de servicios.
- Registro real privado Owner: **2 asociaciones**, todas con propietario coincidente y workspace único, SELECT read-only; ninguna SQLite modificada. Esto verifica el registro existente, no una nueva sesión Google ni habilitación R2 del runtime.
- Prueba real AMEHC desde proceso host QA: **8 archivos, 96.557.945 bytes locales retirados**, recuperación fría de todos con SHA idéntico y JSON de edición idénticos. Originales externos rehasheados iguales. MP4 Stage/Push y MP3 restaurados pasan ffprobe y decode completo.
- Material: vídeo convencional real; audio extraído de ese mismo vídeo con reloj coincidente; INSV real con dos streams HEVC 1920×1920 y AAC. El INSV se conserva como objeto opaco: no es equirectangular cosido ni prueba de edición 360. El MP4 cuyo nombre sugería 360 resultó 1920×1080 plano; no se contó como 360.
- Los resultados de prueba en Projects/Music/Mixer/Mastering se generaron con FFmpeg a partir del fragmento real. **No** se ejecutaron los recorridos completos Stage/Push/Mixer por su API ni una reapertura visual autenticada: se certifica recuperación fría del almacenamiento, no E2E del editor. Los JSON de ejemplo conservan cortes, zoom, captions y fader/pan.
- No se repitió la batería de multipart/interrupciones ni se crearon tokens. El INSV volvió a transferirse únicamente para probar el ciclo nuevo archivo→evicción→recuperación por catálogo.
- Primer intento del harness rechazó la ruta temporal alias /var frente a /private/var. Se corrigió el harness a resolve(), sin relajar la validación, y se repitió la prueba afectada satisfactoriamente. Objetos de QA retirados; script, log e informe privados conservados.

## VM y rollback
Encontrada TERMINATED; arrancada la misma instancia, misma IP, sin recrear recursos ni desactivar idle. Portal/broker JM activos. Sin nuevos despliegues/reinicios de servicios o modificaciones MAIN/FER/Companion. Espacio final **42.87 GiB**.
Rollback: no hay runtime que revertir; el factory sigue deshabilitado por defecto y el público conserva su bundle. Catálogos y código de QA son aislados; no borrar datos de proyectos para revertir. El token existente permanece privado e intacto.

## Continuación exacta
1. En el canal controlado Owner existente, transmitir la selección de medios/proyecto al broker con sesión+CSRF+workspace+generación; validar contra la raíz derivada de owner_state_directory, no aceptar bucket/keys/rutas host arbitrarias.
2. Conectar factory R2 privado solo al broker jmlab y mantener secretos fuera de workers. Reutilizar su red host; no abrir otro servicio ni desactivar PrivateNetwork.
3. Archivo confirmado de subidas/resultados antes de anunciar éxito, hidratación antes del guard/Engine y descarga bajo el mismo Owner. Cleanup al cierre con prueba de cgroup vacío ya implementada; extender confirmación de trabajo/descargas sin after_request destructivo.
4. Ejecutar desde servicio real un Stage/Push y un Music/Mixer guardados, cerrar por Owner, probar ausencia de medios locales, reabrir y descargar; rechazo de otro Owner. Requiere 360 cosido válido para aceptación de edición 360.
5. Solo después, candidato inmutable y rollback/activación exclusivamente JM. Comunicar contrato IPC en #216 antes de desplegar conforme a coordinación entre laboratorios.
