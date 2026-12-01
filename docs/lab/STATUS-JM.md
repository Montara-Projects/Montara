# STATUS — laboratorio Chema / JM
Actualizado: 01/12/2026. Rama feat/jm-r2-private-media-20261130.

## Bloque C Stage — en curso, A/B aceptados y no repetidos
- Runtime JM: Montara **92acce0**, Engine API **c013f79**, Mixer **f15ff91**; worker nuevo generación **19**.
- Companion y perfiles conservados: renderizador aprobado **5e8e4f3**. Se corrige aún la metadata central para anunciar ese renderer, con prueba explícita del bundle.
- Brave real: Save shot aislado (otras 14 tomas idénticas), Swap, zoom/pan convencional y corte 1 movido a 175.333 s; sincronización intacta.
- Cierre Owner confirmado por broker; **0 medios audiovisuales locales** antes de reabrir desde R2. Todos los artefactos de edición comparados idénticos tras reapertura.
- Corregidos límite privado de 99 vistas (132–156 reales), POV guardado, precisión y proyección ancha; timeline ampliada.
- Candidato inicial: Mac Engine 40 PASS; gateway/almacenamiento 50 PASS +22 subtests; JS 17 PASS. Linux 88 PASS +52 subtests y Engine 40 PASS.
- Primera activación revirtió correctamente por campo extra en manifiesto; esquema estricto conservado, preflight real y segunda activación PASS.
- Brave detectó dos regresiones nuevas: carrera play/pause al arrancar el máster y extremo 9.8 s rechazado por precisión decimal. Reparaciones preparadas; aún sin certificación real final.
- Engine **83e7088** corrige extremos redondeados y keyframes anchos. Target nativo 5e8e4f3, sin cambiar código renderer ni Companion.
- Últimos tests Mac: 18 JS PASS; 43 almacenamiento/IPC/compatibilidad PASS; 24 Engine edición/keyframes PASS.
- Próximo: activar candidato corregido con rollback, probar reproducción/keyframes/POV en Brave, cierre/reapertura final y comparación Push.
- Informe: `JM_STAGE_EDITOR_C_20261201.md`. Bloque C **no terminado**, bloque D no iniciado.

## Baseline Push protegido
- Dr Acid: 6 cámaras, 21 tomas, 35 s, 18 captions. No editado ni renderizado durante C.
- MP4 previo verificado en VM/Mac/R2/Brave: H.264 1080×1920/AAC, 14.760.795 bytes.
- SHA `ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239`.
- MAIN, FER, staging236, Core #415 y perfiles Companion no modificados.
