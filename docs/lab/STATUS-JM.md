# STATUS — laboratorio Chema / JM
Actualizado: 17/12/2026. Rama `fix/jmlab-large-edit-plan-20261216`.

## Runtime LAB-JM
- Portal/broker/frontend activo: **a7c8a7d2e6b6fdbc299e355bb5407ffe9ce62d8b**.
- Engine API: **a73ba2ff09715bfe0e06b214eb6603c43258d928**, rama `fix/silent-camera-sync-20261216`.
- Renderer nativo aprobado **f79750d9836ab11874047361b720901620ff2dc2**: core byte a byte y receta verificados; sin nuevo instalador.
- Cambios publicados en ramas y activados sólo en LAB-JM; no representan integración en main.

## Preparación y cancelación
- Dos POST prepare consecutivos reproducían 202→409: reset cancelaba el primer trabajo. Una repetición válida observa el mismo trabajo bajo lock.
- Continue protegido frente a doble clic; un 409 durante cancelación espera hasta 60 s y sólo reintenta después de confirmar parada.
- Trabajo de Stage ligado a página y proyecto; pagehide usa petición autenticada keepalive con generación ya conocida.
- Heartbeat cada 30 s; tras 120 s sin contacto el servidor solicita cancelación, incluso si no recibió pagehide.
- Comparación visual comprueba cancelación durante FFmpeg y termina/recoge su proceso antes de propagarla.
- Cancelación cooperativa: los 120 s son plazo para solicitarla, no garantía de duración total de cada operación interna.
- El trabajo del incidente confirmó cancelled y liberó el bloqueo; worker idle cerrado por control existente del broker para activar.

## Cámara sin audio / cámaras fijas
- Proxy de la cámara sin sonido recuperado como tercera cámara registrada; no se volvió a subir el original.
- Reloj del original inválido y coincidencia visual insuficiente: sincronización real pendiente de confirmar un instante común.
- Detección geométrica de cámaras fijas; ajustes existentes de movimientos y rotación de intérpretes activados.
- Fallo tardío de cobertura: Stage continuaba con una cámara inestable. Ahora frontend y API requieren resolverla antes de construir/exportar; guardia de cobertura conservada.
- Comparador privado de dos fotogramas registrados, sin confirmar automáticamente el desfase. Prueba con proxies reales: 0,341 s /42.319 B JPEG; metadatos idénticos.
- Planes y proyectos guardados mantienen sus SHA durante activación. Sin reconstrucción ni render nuevo.
- Corregido selector CSS que ocultaba todos los inputs de Drop; ahora sólo oculta file. Continue de cámara pendiente no registra otro borrador ni repite preparación.
- Los proxies permiten continuar sin el disco; exportación con originales requiere recuperarlos.

## Validación y límites
- Linux: **178 Engine +20 Montara /23 subpruebas PASS**. Mac: 15 pruebas dirigidas Engine PASS; JavaScript: **15 PASS**.
- Incluye abandono de página, recolección del proceso cancelado, aislamiento por proyecto y rechazo de rutas no admitidas.
- Portal y broker finales comprobados activos y en el mismo bundle; rollback de configuraciones y snapshot consistente del ledger disponibles.
- Brave real: Resolve camera timing abre controles sin pasar por Cameras; tres campos de tiempo visibles y comparación de dos fotogramas recibida/mostrada. Sin confirmar anclaje.
- Sin nuevo `e2e_journey.py` ni aceptación completa de cierre/reapertura; no certificar E2E.
- MAIN, FER, mezcla DSP y perfiles Companion sin modificaciones en esta entrega.
- Referencia histórica Mixer/Full Session: [informe 13/12](JM_MIXER_FINAL_20261213.md); sus tiempos no certifican la nueva ruta Stage.
