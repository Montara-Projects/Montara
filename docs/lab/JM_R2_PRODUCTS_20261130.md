# JM R2 — Push, Music y Mixer, 30/11/2026

Base a8737f5, rama feat/jm-r2-private-media-20261130. Intervención de aceptación aislada; público permanece 99db0ed / Engine e8d50a4 / Mixer f15ff91. No nuevo render Stage, pruebas multipart/tokens/IPC, servicios persistentes ni cambios MAIN/FER/Companion/Core415.

## Contratos corregidos
- Music importa realmente a `library` del Owner; no a la carpeta hipotética Music. Hidratación antes de catálogo/playback y archivado del JSON de importación conectados al broker host.
- AudioProjects contiene el manifiesto y sus fuentes/master_path. GET del proyecto hidrata ese manifiesto y sus referencias antes del resolver de audio. Un ID inexistente llega al 404 nativo, sin fabricar éxito ni generar un 503 por intentar leer un JSON inexistente.
- Mixer enlaza pistas a subidas registradas, para evitar duplicar originales. R2 resuelve exclusivamente `Mixer/<job12>/tracks/<name>` hacia `Uploads/<id32>/<mismo name>`, del mismo root, con registro completo/restored-name válido. Se comprueban padres/target/registro; symlinks externos e incompletos rechazados. `_media_path` estricto no relaja symlinks generales.
- Reproducción del MP3 recuperado: WorkspaceGate permite sólo `Mixer/<job12>/mix.mp3` regular, no enlazado y referenciado por un AudioProject válido del mismo Owner. Conserva Owner/CSRF/generación y límites.
- Se reutiliza el adaptador, callback y dispatcher existentes. Sin credenciales S3 en workers; DynamicUser y PrivateNetwork conservados.

## Muestras y alcance de la prueba
Mismos vídeos/master TuneUp. Los dos WAV de instrumentos de 12 s preparados anteriormente eran silencio digital (máximo -91 dB). Se conservaron intactos y, para Mixer, se extrajeron L/R del máster TuneUp audible existente en temporales privados. Son dos canales reales del mismo máster, **no dos instrumentos independientes**. No nuevos originales ni modificación de TuneUp.

Drivers existentes ampliados con --push-only / --audio-only. API de Montara real, gateway Owner, workers systemd, R2 real; SessionStore de aceptación, NO nuevo Google Login ni prueba visual Brave. La comprobación cold usa cierre reconocido por broker, checkpoint con readback antes de evicción, nueva generación y descargas sin nuevas llamadas render.

## Resultados
**Aceptación final Music y Mixer PASS por API real Linux**: pistas audibles → análisis → faders/pan y guardado → mezcla MP3 → mastering → Music import/playback → cierre broker → evicción verificada → nueva generación → recuperación de controles/medios → descarga de mezcla y máster/reproducción Music byte-idénticas, sin nuevas llamadas de render. Decodificación completa de ambos MP3: exit 0.

Dos cierres comprobados: **7 archivos / 6.163.288 bytes**, **0 medios locales restantes** en cada cierre del workspace QA. Es el mismo lote recuperado y vuelto a retirar; no sumar como ahorro de archivos diferentes. El driver retira sólo sus objetos remotos al finalizar. No se movieron ni borraron originales TuneUp ni datos reales.

Push: editar/renderizar/componer captions/descargar PASS parcial. Primera reapertura cold falla en comparación integral de review. No se afirma pérdida de cortes: aún debe separarse estado efímero del JSON frente a edición persistida. El driver guarda antes/después en la siguiente ejecución instrumentada; no se rebaja la expectativa ni se oculta el fallo.

Music/Mixer: render de mezcla, guardado de controles, mastering, importación Music, cierre y recuperación de controles ejecutados. El primer intento de descargar la mezcla recuperada devolvió 403 en WorkspaceGate; corregido con la referencia de AudioProjects descrita arriba. La repetición final con el guard corregido ha pasado de extremo a extremo para audio.

Pruebas focalizadas: **22 PASS Mac**, **13 PASS Linux**, sin skips: workspace R2/alias/AudioProjects/library/guard de master guardado, API/store de proyectos de audio y Range Music. Se conservan pruebas negativas de target ajeno, symlink y upload incompleto. No repiten el benchmark multipart ni IPC.

## Evidencias, reversión y continuación
Evidencias privadas por ejecución: report.json, closure-proof.json, salidas MP3/MP4 y comparación de review; nunca publicar rutas personales/credenciales. El driver cuenta medios registrados todavía presentes después del cierre: deben ser cero. Compara bytes/hash de descargas antes/después sin rerender y decodifica salidas completas. Limpieza de R2 limitada a objetos propios QA al terminar.

Rollback: no activar candidato; público conserva su configuración y pines. No usar un runtime sin adaptador R2 sobre un workspace ya evictado. Sin despliegue/reinicio público; servicios JM activos, disco 43 GiB libres redondeados.

Continuación exacta: terminar Push cold (review/captions/cortes/MP4) con diagnósticos guardados; no repetir Stage ni inventarios/tokens. Antes de público siguen pendientes concurrencia S3 larga, aceptación visual y preflight/rollback del candidato completo. No se ejecutan esas fases en esta intervención.

## MP3 verificados en la ejecución final

| Archivo | Bytes | Duración | Streams | SHA-256 |
|---|---:|---:|---|---|
| mix.mp3 | 386.193 | 12,042449 s | MP3 44,1 kHz, estéreo | `2329f0a9e11283c989dfe73c411bba6de6b983ecc7014c43adfb83f4cb8e9a14` |
| master.mp3 | 482.925 | 12,048000 s | MP3 48 kHz, estéreo | `97582d0255b6d4dddbc64becf44d3cf32a71b6f34e1b4be88e67b5964c00bfb9` |

Ambos descargados y recuperados byte-idénticos, ffprobe y decodificación completa PASS. Los pequeños márgenes sobre 12 s corresponden a los archivos MP3 observados; no se declara duración exactamente 12,000000 s.


## Actualización posterior — Push frío resuelto
La intervención desde 106e679/b121e95 preserva mtime_ns al restaurar desde R2 y completa Push cold con comparación íntegra de review/timeline/shot/settings/inputs/stages/compose y descarga byte-idéntica sin rerender. Informe: JM_R2_PUSH_RECOVERY_20261130.md. Este documento conserva el bloqueo histórico, ahora superado por esa aceptación API.
