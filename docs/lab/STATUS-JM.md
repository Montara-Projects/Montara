# STATUS — laboratorio Chema / JM
Actualizado: 13/12/2026. Rama `fix/jm-companion-permission-timeout-20261211`.
## Runtime público exclusivamente JM
- Portal/broker y fuente JM: **31b3a18cc16c3a336491d8c2f3d3ad2df7b7b758**, bundle inmutable / 3.091 entradas verificadas.
- Engine API ab348e8; renderer 2b02cab; Mixer f15ff91; Companion 0.6.16 / adaptador JM ad9169f73dca… intactos.
- Broker 512 MiB / CPU200 % / 128 tareas; PrivateNetwork/DynamicUser y credenciales sólo en broker conservados.
- MAIN, FER, Core, Golden References y perfiles/instalaciones Companion sin cambios.

## Mixer — medición real Brave, sesión Google existente
- Copia aislada 13 canciones / 14 pistas, sin reimportar ni detectar; original intacto.
- Reapertura fría desde 0 medios locales: **44,04→16,24 s (−63,1 %)**, n=1 por versión; meta <10 s pendiente.
- Peticiones de apertura: 24 HTTP +1 intento anterior → **15 HTTP** (POST mix +14 pistas), cero fallos HTTP.
- Preparación/análisis/Opus válidos reutilizados; hash PCM **354 ms**, análisis **0 ms / cache hit**.
- Copias de navegador: **10.483.500 B** /14 pistas; decode máximo 1.206 ms; respuesta visual 37,4 ms.
- Caché navegador: **244,9 ms**, nuevo n=1. Save 0,82 s / Apply All 0,90 s anteriores conservados, sin repetir.
- Primera creación de nuevas cachés: 34,53 s en 64d6 intermedio; no atribuirla al candidato final.

## Render local + progreso — PASS de esta ruta
- Una canción de 82,5 s /14 originales; primer frame visible **58,3 ms**; Native HTTP200 en 78,19 s.
- Fases reales: preparación, DSP, mastering, codificación, recepción, persistencia y resultado.
- 14 barras verdes tras recibir MP3 completo (80,54 s); Completed tras persistir (115,99 s).
- **Cero originales/segment enviados; sólo MP3 3.302.921 B**, SHA f016ec232833… idéntico al ya descargado/decodificado.
- 152 sondeos locales: 150 HTTP200 +2 HTTP404 previos al registro del job; no afirmar cero HTTP404 del render.
- Tres intentos activity rechazados antes de HTTP: incidencia anterior no bloqueante, sin abrir rutas indiscriminadas.

## QA, recursos y cierre
- **110 tests +4 subtests Python /14 JS PASS Mac y Linux**; no es nueva suite global e2e_journey ni aceptación humana.
- Broker current hasta512 MiB / eventos max3.589 / cero OOM; worker peak194 MiB; sin ampliar recursos.
- Mac Companion+descendientes directos: CPU muestreada286,9 % / RSS1.288,5 MiB; no árbol completo.
- Gen58 stopped / PID0 / cgroup ausente / cero reservas, medios temporales gestionados y descargas R2 pendientes.
- Original: 13 mezclas /2 resultados, JSON idéntico; QA:13/1; Resume latest restaurado al original.
- Backup consistente SQLite/config/metadatos; rollback compatible **0297cb5 ejecutado y preparado**, sin restaurar DB ni borrar R2.
- Candidatos64d6/50dd tuvieron recuperación fría incorrecta; b532 incompleto revirtió automáticamente; no son rollback.
- Constructor final publica tras verificar inventario; activación valida release antes de detener servicios. Disco16,5 GiB libre.

## Pendiente concreto
- Arranque demo_start aún hidrata el vídeo activo antes de Music; no declarar cero recuperación innecesaria global.
- Medir file/anon y reducir esa hidratación con regresión focalizada Stage antes de paralelizar/prefetch o aumentar RAM.
- Prefetch desactivado: la preparación de otra canción invalida el excerpt activo y no hay beneficio/margen acreditado.
- [Informe, comandos, evidencias y recuperación](JM_MIXER_PERFORMANCE_20261213.md). Sin comenzar cambios pendientes del Engine.
