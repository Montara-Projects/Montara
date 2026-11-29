# STATUS — laboratorio Chema / JM

## Contratos API privados — 29/11/2026
- Rama `fix/jm-api-contracts-20261129`, continúa c5e1e58; conserva Captions 9a717df y Whisper ae504a1.
- Desplegado portal/editor `e80bf09c8598f0d201704d5ecfbdc0b5445a1dbb`; contratos producto: `72bcd75`; corrección de subida Mastering pequeña: `e80bf09`.
- Mastering: inicio/estado/cancelación/resultado. Antes de iniciar exige subida completada y ruta canónica del mismo Owner vía broker, no solo coincidencia de prefijo.
- Mastering nuevo usa subida registrada también para MP3 pequeños; se conserva la ruta previa de audio Stage pequeño.
- Music: catálogo/import multipart/enlace YouTube HTTPS/more/place/créditos JSON/archivo privado. Place comprueba proyecto abierto antes de modificarlo.
- Mixer referencia multipart: un único campo file, 100 MiB máximo, sin campos de ruta; bytes y nombre Unicode preservados.
- Push packs existentes: lectura/latest, revisión/edición, exportación por IDs y medios privados; alias POST específicos para PATCH.
- Crear packs nuevos: 409 explícito. Backend puede descargar medium y reemplazar captions insuficientes; requiere worker instalado-model-only/guarda de calidad/capacidad antes de habilitarlo.
- Show: storyboard/source registrado/captions/timeline y edición escalar/audio. Frontend adjunta project_id; portal contrasta contra worker antes de escribir.
- Source/picture/plantillas y otros campos de archivo se rechazan. Compositor, overlays, biblioteca visual y previews/renders Show avanzados continúan pendientes.
- Autenticación Owner/CSRF/generación/socket conservada; ningún nuevo acceso navegador→localhost ni cambio Companion.
- Correspondencia: 151 patrones, 84 ejemplos admitidos, 62 bloqueados, 2 metadatos y 3 expresiones auxiliares; no equivale a módulos funcionales completos.
- Linux: 56 PASS + 641 subtests PASS, 16.29 s; Node bridge PASS. Incluye dos Owners, fuente canónica/ajena, multipart, alias, scope y rechazos de campos.
- Engine REAL: timeline Show conserva duración, rechaza proyecto ajeno y revisión obsoleta. Sin render ni Whisper.
- Mac: 37 PASS + 611 subtests PASS; uploader JS 19 casos simulados PASS, incluidos Mastering pequeño y Stage sin cambios.
- No se ejecutaron renders completos, proveedores externos ni aceptación visual/humana nueva. Handlers producto del harness son controlados; no presentarlos como DSP E2E.
- VM encontrada TERMINATED durante la continuación: se arrancó la instancia existente, misma IP, sin nuevos recursos ni cambios de configuración.
- Portal/broker saludables; despliegue solo portal/editor JM. Worker pin 8ee1413, Engine 2afcb03, Mixer f15ff91; ningún worker activo tras arrancar.
- Postflight 72bcd75: HTTPS health 200; Music/Mastering/Push privados sin sesión 401; hashes efectivos iguales al código probado.
- PIDs/estado de servicios protegidos permanecieron iguales durante la activación; no se abrieron proyectos ni reiniciaron brokers.
- Almacenamiento: antes 2.14 GiB; tras arranque 2.59 GiB; final observado 2.41 GiB. Variación no atribuida a limpieza; cero archivos borrados.
- Cachés identificadas: pip 4 KiB, uv 384 KiB; fixture auditoría 2.6 MiB. Rollbacks 183 MiB cada uno se conservan; ahorro certificado 0 MiB.
- Rollback: restaurar drop-in portal y release.env de copia protegida, comprobar inactividad y reiniciar solo portal JM; bundles anteriores conservados.
- Informe y pendientes: docs/lab/JM_API_ROUTES_20261129.md. MAIN/FER, arquitectura, datos y Companions intactos.
