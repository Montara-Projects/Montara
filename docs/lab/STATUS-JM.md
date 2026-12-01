# STATUS — laboratorio Chema / JM
Actualizado: 02/12/2026. Rama feat/jm-r2-private-media-20261130.

## Bloque C Stage — abierto; A/B aceptados, no repetidos
- Runtime JM: Montara **843a3fe**, Engine API **83e7088**, Mixer **f15ff91**; worker generación **22**.
- Renderizador Companion aprobado **5e8e4f3**, compatibilidad demostrada con manifiesto protegido. Companion/perfiles intactos.
- El propietario detectó parpadeo real: reproducción continua **FAIL**, pausada y desactivada por defecto en 843a3fe.
- Brave normal: proyecto reabierto con sus **15 tomas**, editor visible y control problemático ausente; capturas sucesivas estables.
- Cuatro artefactos de edición comparados idénticos; **60 hashes Push** protegidos idénticos. Disco libre: **34,28 GiB**.
- Candidato **161ed26**, todavía sin activar: espera metadata del máster privado antes de arrancar vídeo; Stop/error y relojes protegidos.
- Reproducción aislada con medios reales + bridge real + Brave instalado: antes FAIL (121 muestras prematuras, salto 5,979→0,010 s); corregido PASS, cero saltos/errores y dos tomas completas.
- HTTP de sesión/ensure y demora son fixtures; no equivale a Google/gateway público ni a certificación completa del parpadeo.
- Última batería focalizada: **9 JS PASS**. Tres casos RED contra 843a3fe y GREEN con corrección. Driver Python/sintaxis/whitespace PASS.
- Ediciones reales anteriores: Save shot aislado, Swap, zoom/pan, corte 175.333 s, POV ancho y curva de dos keyframes guardados.
- Cierres Owner confirmados y reaperturas R2 conservaron artefactos/offsets; primera reapertura con cero medios locales verificada.
- Engine previo: Linux 41 PASS; acceso/R2 90 PASS +52 subtests. No repetir batería completa por corrección JS aislada.
- Pendiente: reproducción corregida en Brave público antes de reactivar; drag real, precisión HTML de keyframes y recuperación final de todo el estado.
- Informe y continuación: **JM_STAGE_EDITOR_C_20261201.md**. Bloque D no iniciado.

## Push protegido
- Dr Acid: 6 cámaras, 21 tomas, 35 s, 18 captions; no editado ni renderizado en C.
- MP4 previo: H.264 1080×1920/AAC, 14.760.795 bytes.
- SHA ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239.
- MAIN, FER, staging236, Core #415 y Companion no modificados.
