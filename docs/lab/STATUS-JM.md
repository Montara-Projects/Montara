# STATUS — laboratorio Chema / JM

## Captions privado restaurado — 29/11/2026
- Rama: `fix/jm-private-captions-compose-20261129`, desde portal JM `c0dfaca`; código probado/desplegado `9a717df63edf2eba48776ff975f77d8950e85103`.
- Causa: faltaban GET/POST `/api/v1/wizard/compose` tanto en browser bridge como en clasificador HTTP privado; Apply no alcanzaba el renderer existente.
- Comparación focal: bloque Captions JS idéntico a G01 `67f7f35`; model.py/burn.py actuales idénticos a G04 `f819e7d`. Controles procedentes de `7c4aca6` conservados, sin copiar una rama antigua.
- Cambio: acceso explícito compose + esquema cerrado/acotado de texto, tiempos, estilos, fuentes y título; rechaza rutas/medios/proyectos arbitrarios. Owner/CSRF/workspace/generación/socket siguen obligatorios.
- Mac: 14 pruebas contrato/negativos PASS; Node browser bridge PASS (GET/POST, CSRF, generación, consultas y métodos prohibidos).
- Linux focal: **31 PASS + 10 subtests PASS**, 18.49 s; Engine real vía gateway Owner y socket Unix verificado, no renderer simulado.
- MP4 descargado del gateway: 3.000 s, H.264 1080×1920 + AAC, 51,529 bytes, ffprobe y decode A/V completo PASS.
- SHA-256: `04983666490c71f19bba61e3799f43e38bd4f0297d02866f333cc7ed7ca87883`.
- Fotogramas revisados: 0.1 s sin texto, 0.8 s MONTARA CAPTIONS blanco, 2.1 s QA EXPORT naranja; píxeles/color/intervalos verificados. Datos de cues conservados al leer; segundo Owner aislado.
- Evidencias sintéticas conservadas en VM y Mac; informe versionado `docs/lab/JM_CAPTIONS_COMPOSE_20261129.md`.
- VM encontrada TERMINATED: arrancada la instancia existente sin cambiar configuración, IP ni recursos; montara-idle conservado.
- Despliegue: solo portal JM 8130, nuevo bundle inmutable 9a717df; editor servido/worker conservan 8ee1413, Engine 2afcb03, Mixer f15ff91. Ningún submódulo modificado.
- Postflight: salud PASS; bridge/compose sin sesión 401; servicios protegidos y PIDs de workers sin cambios durante activación; 44 JSON de edición intactos. Espacio final observado 2.96 GiB.
- Rollback preparado: copia root-only del drop-in anterior c0dfaca; restaurar SOLO configuración del portal JM y reiniciar ese portal tras comprobar inactividad. No se ejecutó rollback innecesario.
- Alcance: prueba autenticada con identidades sintéticas; no nueva aceptación humana Google/Brave ni concierto completo. Whisper, zoom, Mixer, arquitectura, MAIN/FER/Core y Companions fuera de alcance.
- Para usar: hard refresh JM, volver a Captions, editar y Apply; sin reimportar ni reinstalar Companion.
- Continuación exacta: verificar Apply/descarga con el proyecto del propietario en Brave. No reauditar historia ni repetir render de Stage; usar el base existente. No afirmar probadas visualmente todas las combinaciones de estilos/efectos.
