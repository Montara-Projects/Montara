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

## Pendiente de aceptación

Completar checkpoint reconocido por broker; activar candidato; Brave: Continue → cámaras/POV → Frames/editor → reproducción/audio → guardar/cierre/reabrir; recuperación de MP4 anterior cuando exista para ese mismo proyecto, sin fabricar un resultado de otro concierto. No se declara resuelto el P0 por un HTTP 200 aislado.
