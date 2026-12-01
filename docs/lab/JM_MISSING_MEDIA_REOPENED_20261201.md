# LAB-JM — P0 reabierto: fuentes legacy ausentes

01/12/2026. Base pública 017de1e / Engine cac3f6e / Mixer f15ff91.

## Alcance y reproducción

La sesión Google visible en Brave público correspondía a un concierto existente diferente del workspace citado en la solicitud. Se siguió esa sesión real, sin mezclar propietarios ni sustituir proyectos. La referencia inicial conserva su recuperación previa, que no acredita el concierto abierto.

Brave reprodujo `POST /urano/v1/native/rpc/api/v1/wizard/draft` **409**, `private_media_missing`. Back to footage abrió los seis vídeos y el máster ya registrados, sin reimportarlos. Las siete rutas primarias carecían de bytes locales y de catálogo R2 legacy. El rechazo era legítimo: eliminar el guard habría permitido avanzar con fuentes inexistentes.

## Recuperación verificable

- Tres proxies: tamaño y huella coinciden con los registros privados existentes.
- Tres proxies restantes: reconstruidos exclusivamente desde originales cuyo nombre, tamaño y huella coinciden con `preview_of`; original inalterado, H.264/AAC, 1280×720, 25 fps y duración comprobados.
- Los proxies regenerados reciben tamaño/huella/fecha reales, no recibos históricos inventados. Se mantienen las rutas e identificadores de cámara.
- Máster recuperado de una copia local existente: mismo tamaño registrado y correspondencia de señal con una previsualización guardada, en su tiempo maestro (correlación 0,9750875). SHA completo registrado privadamente.
- **7 medios / 197.763.436 bytes** archivados con SHA y lectura completa de vuelta desde R2. No se importaron nuevamente los originales.
- Backup privado previo de metadatos y registros de subida. **50 JSON de edición** ajenos al registro de fuentes conservados idénticos; cortes y ajustes no regenerados.

## Correcciones

1. El checkpoint comprueba las fuentes primarias del proyecto seleccionado antes de retirar ningún medio. Una fuente sin copia local ni recibo remoto verificable bloquea el cierre. No se impone la validez de todos los proyectos legacy al seleccionado.
2. La hidratación recorre también claves de diccionarios que representan cámaras; después exige las fuentes primarias seleccionadas.
3. La interfaz recupera cámara/rol/sujeto, duración, formato y rango de audio canónicos. En el concierto guardado eran 35 segundos desde 43,836498, mientras el formulario mostraba 30 segundos.
4. Continue de cámaras abre el plan ya editado si configuración y etapas son válidas e inalteradas. Los cambios reales siguen invalidando/preparando; no se ocultan diferencias.
5. Engine permite reconstruir previews de un plan terminado tras un export fallido, sin cambiar su error ni ejecutar mientras existan tareas activas.

Referencias: G01 y G08 del catálogo en la rama de auditoría; mecanismos existentes `editor_state`, `review`, archivo R2 y cierre Owner. No se sustituyen por otra arquitectura.

## Pruebas ejecutadas

- RED R2: 2 FAIL / 17 PASS antes del arreglo; GREEN **19/19**.
- Mac Montara focal: **50 PASS +22 subtests**; Node **7 PASS**.
- Engine RED: preview de plan recuperado con export fallido devuelve 409. GREEN real FFmpeg: endpoint entrega MP4 y conserva plan/error.
- Mac Engine: **17 PASS** (previews y reapertura/edición independiente de toma).
- Linux bundle final: **85 PASS +52 subtests**, **17 PASS Engine**, launcher systemd de aceptación arranca/cierra con bundle verificado.
- No equivalen a aceptación completa Brave. Resultado del runtime y reapertura: pendiente de terminar el checkpoint Owner previo al despliegue.

## Protección y reversión

Candidato inmutable Montara 4442fdc, Engine 5e8e4f3, Mixer f15ff91. Bundle anterior 017de1e/cac3f6e retenido e íntegro, compatible con catálogo R2. No volver a una versión sin recuperación R2. Antes de cambiar portal/broker: cierre confirmado, ningún trabajo activo, backup SQLite consistente y configuración, conservación de datos y comparación de servicios protegidos. Solo LAB-JM.

## Aceptación pública completada — 01/12/2026

El propietario eligió expresamente el concierto ya abierto: seis cámaras, 35 segundos y 21 tomas. Es Push (`platform=reel`), no se presentó como una prueba nueva de Stage sincronizado. El proyecto de la referencia inicial pertenece a otra identidad y se mantuvo separado.

### Runtime y nuevas causas corregidas

- Portal/broker **7c2b637**, worker real generación **18**, Engine **5e8e4f3**, Mixer **f15ff91**. Manifiestos inmutables verificados; se conservan los tres arreglos requeridos por la solicitud inicial.
- La admisión fría necesita recuperar datos y arrancar el worker. Ahora informa HTTP **202** mientras el Future real sigue pendiente; llamadas concurrentes comparten ese arranque y sólo reciben generación al estar listo. Brave mostró recuperación privada y luego la edición. Los 503 auténticos no se reintentan silenciosamente.
- El adaptador de medios ya no asigna `src=''` antes de recibir el blob autorizado: eso emitía errores nativos prematuros aunque la solicitud acabara en 200. Regresión RED/GREEN para vídeo, imagen y audio.
- Al descargar `/wizard/result`, el gateway archivaba `@active`, incluyendo todas las cachés históricas del proyecto y bloqueando solicitudes del mismo Owner. Ahora obtiene del worker autenticado la identidad del resultado y archiva **sólo ese MP4**, restringido al proyecto y raíz del propietario; un fallo R2 sigue impidiendo declarar éxito.
- Un perfil privado de hidratación registró 3.214.310 llamadas recursivas de búsqueda, en gran parte muestras numéricas de análisis. Se inspeccionan las mismas posibles referencias mediante recorrido iterativo, conservando claves de diccionario y validando cada fuente distinta. Medición posterior sin perfil: 2,047 s, cero transferencias. No se afirma un factor de aceleración comparando instrumentos distintos.
- Se excluyen únicamente JSON dentro del scratch oculto de segmentos FFmpeg, eliminado por Engine al finalizar; no se ignoran JSON persistentes corruptos ni fuentes primarias ausentes.

### Evidencia real del concierto

| Paso | Resultado |
|---|---|
| Back to footage y Continue del mismo proyecto | PASS, seis vídeos/máster recuperados |
| Your reel, cámaras y editor | PASS; 21 tomas existentes, cambio de cámara en modal y Cancel sin alterar plan |
| Previews y audio | PASS, tres previews decodificados y playback real en Brave |
| Render y captions | PASS; resultado existente terminado con 18 captions, imagen incrustada comprobada en fotograma y Brave |
| Cierre reconocido por broker | PASS; dos Owners JM inactivos cerrados mediante su canal autorizado, sin kill ni edición del ledger |
| Evicción segura | PASS; cero medios en raíces gestionadas antes de reapertura, tras readback R2; papelera histórica fuera del alcance |
| Reapertura fría | PASS, generación 18, misma fase Result y mismos hashes de artefactos, settings y editor_state |
| Descarga después de reapertura | PASS, Brave muestra **14,1 MB · Hecho**, mismo SHA y ningún nuevo render |
| Validación MP4 | PASS, H.264 1080×1920, AAC, 35,000 s; decodificación completa de ambos streams en VM y Mac |
| Audio maestro | Correlación 0,9924166 con el tramo elegido, compensando 21,875 ms de retardo de codificación |
| Aislamiento | Owner ajeno 403 en aceptación pública previa; controles sesión/CSRF/generación y aislamiento probados en suite final |

Archivo: **14.760.795 bytes**. SHA-256 **ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239**: R2, API pública autenticada, descarga Brave y copia guardada en el proyecto del Mac coinciden. El MP4 de otra cuenta nunca se utilizó como resultado de este concierto.

### Pruebas finales y límites

- Mac: `pytest` focal de workspace/browser/storage/R2/broker/IPC/draft/result: **73 PASS +22 subtests**.
- Node: pending media, cold admission, saved edit, project recovery y Back to footage: **15 PASS**. Bridge monolítico PASS en la revisión previa, sin cambios posteriores en él.
- Linux bundle final: **95 PASS +52 subtests**; launcher systemd de aceptación arranca y cierra con manifiesto verificado.
- Engine: **17 PASS** de previews/reapertura de la revisión fijada, sin cambio posterior.
- No se ejecutó la batería E2E general ni se certifican otras cuentas/proyectos legacy, sincronización Stage nueva o 360°: el concierto probado usa seis cámaras planas.

### Reversión y estado protegido

Backup consistente de SQLite y drop-ins, metadatos privados y bundles anteriores retenidos. Reversión de código mediante los drop-ins/archivo de release respaldados, **manteniendo el catálogo R2 actual**; nunca restaurar una base antigua sobre proyectos recientes ni volver a una versión sin R2. El adaptador anterior recuperó un objeto del catálogo actual en scratch aislado con SHA correcto; no se hizo rollback vivo por no ser necesario.

Broker verificado 512 MiB / CPU 200% / Tasks128; worker DynamicUser/PrivateNetwork y sin variables de credenciales R2. Estados y PID de servicios protegidos sin cambios. Sólo portal/broker JM y sus workers autorizados renovados. Disco final: **35,96 GiB libres**. Sin cambios en MAIN, FER, Companion, staging236 ni Core415; sin nuevos servicios, bases o tokens cloud.

Continuación: aceptación personal del propietario sobre el concierto reabierto y el MP4 descargado; no necesita reimportar, reasociar ni renderizar de nuevo.
