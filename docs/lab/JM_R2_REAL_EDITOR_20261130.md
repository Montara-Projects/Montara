# R2 — aceptación del editor real, 30/11/2026

## Alcance y resultado
Intervención limitada a 20 minutos. Runtime público JM 99db0ed / Engine e8d50a4 / Mixer f15ff91 sin activar ni reiniciar. Candidato sobre 9103faa + 5eee888. **Aceptación completa BLOCKED**.

AMEHC no estaba montado. El propietario autorizó TuneUp. Se leyeron originales sin modificarlos; muestras de 12 s: vídeo rectilíneo, equirectangular cosido válido y audio con el mismo reloj; dos pistas WAV reales. El original 360 tiene Spherical Mapping=equirectangular, 3840×1920; el fragmento reducido conserva la proyección pero requiere camera_type=360. Las dos vistas son derivadas del mismo original: no se presentan como dos cámaras físicas.

## Evidencias reales Linux
- App real create_montara_app y NativeOwnerWorkspaceGate, gateway y transporte Owner existentes, workers systemd DynamicUser/PrivateNetwork. Sin endpoints simulados de render.
- Sesiones de aceptación SessionStore sintéticas; NO prueba visual Brave ni nuevo Google Login.
- Ensure + importación de dos vídeos y WAV: PASS por API real.
- Catálogos privados de QA: 3 objetos / 7.948.456 bytes por workspace después de importar. Archivado mediante adaptador real y verificación existente; sin repetir la batería multipart anterior.
- Proyecto/draft y prepare Stage aceptados. Poll posterior GET api/v1/wizard/status devuelve 503 Private original editor unavailable. El journal del worker registra respuestas 200 hasta 13:04:39 UTC. No está demostrada todavía la causa: hay que distinguir fallo del canal/hidratación del gateway y respuesta del Engine.
- No se alcanzaron render Stage/Push, Music/Mixer, captions, cierre frío/reapertura ni descarga sin render. BLOCKED; no extrapolar las pruebas anteriores del fixture FFmpeg.
- Concurrencia live: pendiente. El primer detector no encontró transferencia activa (el upload podía reutilizar contenido); no hay medición válida de latencia bajo S3 lento.
- Finalización de workers exclusivos de QA confirmada en journal. No se detuvieron workers de usuarios.
- Disco: 43 GiB libres (df redondeado). Portal/broker JM activos. Work portal encontrado inactive tras arranque de VM: no se tocó y no se declara salud global PASS.

## Código y pruebas
- Listener Owner existente: pool limitado a 4 ejecutores / 8 peticiones admitidas. La transferencia de un Owner no ocupa el único hilo; operaciones mutantes del mismo Owner serializadas.
- Comprobación de SHA antes de publicar catálogo: rechaza archivo cambiado entre lectura inicial y subida.
- 42 tests + 34 subtests PASS en Mac: test_r2_file_transport, test_r2_workspace_lifecycle, test_r2_broker_lifecycle, test_r2_owner_ipc, test_native_owner_broker_policy, test_native_owner_systemd_entry. No son aceptación de render Linux.
- Driver reproducible tests/e2e_r2_real_editor_linux.py; copiar r2_real_editor_worker.py como worker.py y r2_real_editor_client.py como client.py en directorio QA root-owned, junto con código urano/vendor y media/{camera-a.mp4,sphere.mp4,master.wav,track-0.wav,track-1.wav}. Ejecutar con Python del Engine y --code, --bundle, --engine. Requiere configuración privada host existente. Nunca ejecutarlo contra datos reales de proyectos.

## Continuación exacta / rollback
1. Instrumentar sólo las categorías internas del fallo hydrate/connect/status en QA, sin credenciales/identidades ni URLs firmadas. Conservar error explícito y no añadir fallback local.
2. Repetir desde draft/prepare con estas mismas muestras; no repetir inventario/multipart.
3. Corregir el 503 y completar render/edit/captions/download, Music/Mixer y reapertura fría. Verificar hashes de cortes y descargas sin rerender.
4. Medir dos operaciones durante un objeto nuevo realmente transmitido por S3; evitar deduplicación en el objeto de prueba.
5. Activación pública sigue prohibida hasta aceptación. Rollback actual: no activar candidato; público conserva 99db0ed. Harness retira sólo sus objetos y unidades de QA. Originales autorizados intactos.

Incidencia: montara-idle apagó la VM a 12:56:34 UTC durante preparación. Se arrancó la instancia existente, sin cambiar idle, recursos o configuración; no se creó infraestructura.

## Actualización posterior — 503 resuelto
La intervención desde d0d4297 identificó Cache normalizado omitido por el adaptador y completó Stage sync/edit/render/reopen/download con MP4 verificado. Véase **JM_R2_STAGE_503_20261130.md**. Este informe conserva el fallo histórico; ya no es el bloqueo vigente de Stage. Push/Music/Mixer/concurrencia siguen fuera de esa aceptación focalizada.
