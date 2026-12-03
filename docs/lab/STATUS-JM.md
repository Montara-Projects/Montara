# STATUS — laboratorio Chema / JM
Actualizado: 03/12/2026. Rama feat/jm-r2-private-media-20261130.

## Bloque C Stage — reproductor activado y verificado en JM
- Runtime **19b7c98**, Engine API **83e7088**, Mixer **f15ff91**, worker **30**.
- Renderer Companion aprobado **5e8e4f3**; perfiles/instalaciones intactos, compatibilidad por manifiesto protegido.
- **161ed26** espera el máster privado; **deb62bd** corrige el bucle de corte por solapamiento de 0,333 μs.
- **c6c5736** precarga tres tomas y acota blobs; Brave autenticado real: 15 tomas en orden, 1.246 frames, todos los HTTP 200.
- Runtime final: transiciones **38–160 ms**, desfase de relojes AV máx. **49,474 ms**; fin normal, HTTP 200.
- **25a4726** real: 1.262 frames / 3.235 muestras, 15 tomas; 0 retrocesos >100 ms incluyendo pausa/reanudación.
- Control Play edit activo por defecto en Owner JM tras recarga normal; sin flag manual ni cambios a otros despliegues.
- Arrastre humano de corte 2 a **185,633333 s PASS**: sólo segmentos 1/2 afectados; otras 13 tomas, offsets y keyframes idénticos.
- Keyframes toma 4 PASS: extremo **8,533333 s**, yaw166,2→170/FOV169; sólo segmento 3 cambiado, otras 14 idénticas.
- POV guardado restaura encuadre y limpia curvas ajenas; Cancel preserva el plan. Zoom/pan plano y Swap ya comprobados.
- Cierre Owner 27 confirmado, cero audiovisuales locales antes de reapertura fría; worker 28 usa bundle nuevo.
- **6/6 archivos** de proyecto/edición idénticos tras cierre/reapertura R2; **60/60** hashes Push idénticos.
- Backups consistentes SQLite/configuración; rollback R2 **c6c5736/83e7088**, no volver a versiones pre-R2.
- DynamicUser/PrivateNetwork conservados; broker **512 MiB / 200% / 128**. Disco tras recuperación: **33,26 GiB**.
- VM existente arrancada tras autoapagado de inactividad; montara-idle/configuración/recursos intactos.
- **18 pruebas JS/bridge/editor PASS**; regresiones RED/GREEN documentadas. Tests previos Engine/R2 no repetidos.
- Informe/evidencia: **JM_STAGE_EDITOR_C_20261201.md**, trazas privadas de frames/relojes sin medios ni credenciales en Git.
- C4 pendiente: captura comparable de latencia Save shot/Swap; funcionalidad previamente comprobada, no inventar tiempos. A/B no repetidos; D no iniciado.

## Bloque D — native-recipe reparado; exportación pendiente
- HTTP500 reproducido: proof AST Python3.12 frente a worker3.11; renderer real idéntico.
- **19b7c98** normaliza sólo type_params vacío; proof/core/receta protegidos y rechazos conservados. Sin cambios UI/player/Engine/Companion.
- 4/4 tests en3.11 +4/4 en3.12; 2 gateway PASS; RED contra código previo.
- Cierre Owner29 confirmado, bundle inmutable, worker30; público **HTTP200 /15 tomas /2 fuentes /renderer5e8e4f3**.
- 6 hashes edición +60 Push idénticos; dos originales localizables en Companion. Rollback R2 a25a4726.
- Render/descarga/recuperación del MP4 aún no certificados; solicitado Frames→Render al propietario por bloqueo del control de Brave.
- Informe: **JM_STAGE_D_NATIVE_RECIPE_20261203.md**. No iniciar E.

## Push y entornos protegidos
- Dr Acid: 6 cámaras, 21 tomas, 35 s, 18 captions; no editado/renderizado durante C.
- 60 hashes de metadatos idénticos tras activación final; MP4 previo conservado en R2.
- MAIN, FER, staging236, Core y Companion no modificados.
