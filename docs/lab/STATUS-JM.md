# STATUS — laboratorio Chema / JM
Actualizado: 02/12/2026. Rama feat/jm-r2-private-media-20261130.

## Bloque C Stage — en aceptación real; A/B no repetidos
- Runtime JM **deb62bd**, Engine API **83e7088**, Mixer **f15ff91**, worker **25**.
- Renderer Companion aprobado **5e8e4f3**, perfiles/instalaciones intactos; manifiesto de compatibilidad protegido.
- **161ed26** corrige el arranque prematuro frente al máster privado; no bastaba para la transición real.
- **deb62bd**: bucle 2→2 demostrado por solapamiento de 0,333 μs entre end/start; transición por índice exacto y seeks por ticks/fps.
- Brave normal + Google existente + gateway/broker/worker públicos reales: **15 tomas en orden, 15 cargas, 1.229 frames**, cero retrocesos >100 ms, reloj AV máx. **40,13 ms**, 0 errores HTTP.
- Altura estable de 420 px; no oscilación de encuadres observada. Caches frías causaron esperas: no se declara continuidad sin pausas.
- **c6c5736**: precarga limitada a 3 tomas, blobs acotados y fin de review consistente; test PASS, bundle/preflight preparado, **sin activar**.
- Control continuo público **OFF por defecto**; sólo se habilitó en la pestaña de aceptación. No considerar esta cuarentena una reparación completa.
- Keyframes guardados realmente en toma 4: extremo 8.533333 s, yaw 166.2→170, FOV 169; sólo segmento 3 cambiado, otras 14 tomas y offsets idénticos.
- POV guardado probado en UI: restaura sus valores y limpia curvas ajenas; Cancel conservó la edición.
- Arrastre automático no entrega movimiento con botón ni pointerup (registro DOM). Gesto pendiente solicitado al propietario; no interrumpir esa prueba.
- Tras el apagado nocturno, VM existente arrancada sin cambios de configuración/recursos. Cierre Owner generación 24 confirmado; 4 artefactos idénticos.
- Worker conserva DynamicUser/PrivateNetwork; broker 512 MiB, CPU 200%, TasksMax 128. Última activación: 34,12 GiB libres.
- Regresiones locales: **16 JS PASS**, más test específico de precarga PASS; casos RED contra versiones defectuosas.
- Próximo: validar arrastre; probar precarga en Brave; cierre/reapertura final R2 y activación exclusiva JM. No repetir A/B ni iniciar D.
- Informe: **JM_STAGE_EDITOR_C_20261201.md**. Evidencias privadas de trazas/fotogramas fuera de Git.
- Coordinación: #216 comentario 7341524901; #415 comentario 7341523808. Core/ADR no modificados.

## Push protegido
- Dr Acid: 6 cámaras, 21 tomas, 35 s, 18 captions; no editado/renderizado durante C.
- 60 hashes de metadatos idénticos en última comprobación; revalidar tras cierre final.
- MP4 previo H264 1080×1920/AAC, 14.760.795 bytes, SHA ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239.
- MAIN, FER, staging236, Core y Companion no modificados.
