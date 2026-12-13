# JM — Mixer: recuperación fría y progreso real, 13/12/2026

## Estado y alcance

**Runtime JM: `31b3a18cc16c3a336491d8c2f3d3ad2df7b7b758`. Funcional focalizado PASS; objetivo frío <10 s pendiente.** Portal/broker y fuente JM del editor comparten el bundle inmutable verificado (3.091 entradas). Engine API `ab348e8`, renderer `2b02cab`, Mixer `f15ff91`, Companion `0.6.16`, adaptador JM `ad9169f73dca…` conservados. El bootstrap del worker sigue siendo el wrapper previamente aprobado; no se confunde su versión con el bundle JM ni se le atribuye un cliente R2 inexistente.

Se reutilizaron los PASS de `0297cb5`: Save Mix, Apply All, mezcla con panorama y recuperación SHA. Sin nuevas importaciones, detección del concierto, renders de trece canciones ni batería global `e2e_journey`. Google corresponde a la sesión real ya abierta en Brave habitual, no a un login OAuth nuevo ni a una sesión sintética. Prueba sobre la copia aislada existente: 13 canciones / 14 pistas; concierto original intacto. MAIN, FER, Core, Golden References y Companions sin modificaciones.

## Resultado ANTES / DESPUÉS

| Operación | Referencia 0297 | Resultado real | Alcance |
|---|---:|---:|---|
| Mixer frío desde R2 | 44.041 ms | **16.240 ms** | n=1 por versión; cero medios gestionados locales antes de reabrir |
| Apertura desde caché del navegador | 194–256 ms | **244,9 ms** | nuevo n=1; Back y mismo botón Mixer |
| Peticiones durante apertura fría | 24 HTTP + 1 intento de actividad | **15 HTTP** | POST mix + 14 pistas; sin prepare ni sondeos de análisis |
| Análisis automático | repetido por nuevo job | **0 ms / cache hit** | misma fuente PCM, tipos y pines verificados |
| Hash completo de las fuentes preparadas | no separado | **354,2 ms** | se conserva, no se sustituye por nombre/mtime |
| Primer feedback del Mixer | 14,9 ms | **37,4 ms** | clic→requestAnimationFrame |
| Primer feedback del render | no certificado | **58,3 ms** | barras visibles en Brave real |
| Exportación compatible | cero originales enviados | **cero originales enviados** | sólo MP3: 3.302.921 bytes |

Reducción de reapertura fría: **63,1 %**. No significa que una canción nunca preparada abra en 16 s. La primera creación de las nuevas cachés se midió en el candidato intermedio `64d6e3c`: 34,53 s, incluyendo extracción/análisis/compresión; no se repitió invalidando cachés válidas en el candidato final.

Save Mix 0,82 s y Apply All 0,90 s son evidencia anterior conservada, no mediciones nuevas. No se presenta esta muestra única como distribución estadística ni como aceptación humana nueva.

## Desglose demostrado

- Validación del catálogo real, 2.432 entradas, misma VM y sin profiler: mediana **254,1→115,4 ms**, n=5. La cifra inicial ~662 ms procedía de cProfile y **no** es una comparación homogénea con el nuevo cronómetro.
- POST mix real: **4.995,6 ms** de fetch; Server-Timing `owner=4302,1`, `broker=13,5`, `engine=374,8` ms. Hash de PCM 354,2 ms dentro de Engine; análisis reutilizado 0 ms. Owner agrega autenticación, selección y recuperación R2: no se inventa una división independiente HEAD/GET/fsync/hash de descarga que no se instrumentó.
- Catorce preescuchas: mediana fetch **4.385,2 ms**, máximo **7.231,7 ms**; incluyen cola Owner y entrega, no sólo red. **10.483.500 bytes** comprimidos decodificados, 14/14 pistas; decodificación máxima 1.206,2 ms. Las copias ligeras válidas se recuperan y no se vuelven a codificar.
- En la copia, los PCM acotados suman 100.664.900 bytes (~96 MiB). Se verifican antes de reutilizar el plan. No se descargan los originales completos para analizar de nuevo la canción.
- El coste de FX no se presenta como benchmark separado: no se cambió DSP ni se forzó una regeneración. La instancia vendor se inicializa bajo el lock existente si un job recuperado necesita FX/render.

## Causas y correcciones

Se contrastaron G07 (`bc8f2dd`, contrato Mixer aprobado) y G08 (`736eee6`, persistencia de audio). Se conservan sus controles y recuperación; la preparación histórica también borraba la preescucha. No se trasplantó una rama completa ni se modificó el catálogo Golden.

1. `_media_path` construía miles de objetos Path por validación. Usa `os.lstat` sobre cada antecesor y conserva todos los controles de enlaces/permisos. No cachea pruebas de seguridad del filesystem; una sustitución posterior por symlink se vuelve a rechazar.
2. Abrir la canción eliminaba siempre su preescucha. La identidad de preparación incluye sesión/fuentes registradas, intervalo, offsets, formato, selección de pistas vacías y punto de preescucha. Un cambio invalida la preparación; una coincidencia permite recuperarla sin volver a extraer.
3. Cada job aleatorio perdía el análisis y la copia Opus del job anterior. La caché Owner usa SHA completo de PCM acotado, tipos, Mixer y código del adaptador; guarda **sólo el plan automático**, no faders del usuario. Cada apertura mantiene job nuevo y remapea las rutas del plan a ese job: no comparte referencias/estado entre pestañas.
4. POST mix con un plan cacheado rearchivaba sus fuentes porque eran cadenas de medios dentro de JSON. Ese handler produce metadatos; conserva hidratación/validación de entradas y deja el archivado de resultados reales y el checkpoint intactos.
5. Las peticiones de pista/resultado recuperaban carpetas enteras. La selección exacta se resuelve en el **broker host**, mediante `media_owner` existente y referencias internas `@read:`. Verifica Owner, workspace, generación, FD/UID, manifiesto, alias registrado, catálogo y SHA. No se añadió ruta pública ni servicio, token, base de datos o credencial de worker.
6. Recovery/latest, Session/latest y packs/latest leen metadatos; no requieren recuperar el vídeo activo. Branding queda limitado a Branding. Un waveform guardado lee su caché; si falta, se conserva la recuperación normal para generarlo. El resultado recupera únicamente el MP3 registrado; el handler sigue comprobando su firma de mezcla.
7. El frontend reutiliza la preparación/plan válidos y evita un GET de estado si POST mix ya devuelve ready. Conserva Promise.all para transferir/decodificar y la caché caliente existente.

Archivos de producto: `app.py`, `full_session.py`, `mixer_preview_cache.py`, `web/montara.js`, `web/full-session.js`, `urano/{r2_private_s3,private_broker_service,native_owner_web_gateway,native_owner_workspace_gate}.py`. Commits: `22d5bda`, `64d6e3c`, `50dd1a7`, `b532523`, `31b3a18`.

## Render real y barras

Se pulsó Export selected songs en la misma ventana Montara y sobre una única canción de 82,5 s. No había carpeta local de proyecto asociada en esa copia: no se escribió en la carpeta del concierto original. Companion leyó los originales locales y devolvió HTTP200 en **78.193 ms**. No se interpreta esta duración frente a 63,6 s anteriores como una mejora/regresión DSP: son muestras con estados de preparación diferentes.

Secuencia observada: comprobación de mezcla → comprobación Companion/plan → preparación → DSP → masterización → codificación → recepción → persistencia → resultado. Primer frame visible **58,3 ms**. Las 14 barras se ponen verdes a **80.536 ms**, después de recibir el MP3 completo. La fila de resultado sólo declara Completed a **115.986 ms**, después de registrar/persistir el resultado. No se inventaron finales individuales para pistas que el DSP procesa conjuntamente. El indicador porcentual intermedio procede del progreso nativo, no de un temporizador.

- Un POST mix-song y 152 consultas locales de progreso: 150 HTTP200 y **dos HTTP404 de arranque** antes de registrar el job (2.317/2.829 ms). Son transitorios del contrato existente, no un fallo ocultado ni un PASS «cero errores HTTP» del render.
- Tres intentos `/montara/activity` rechazados antes de HTTP siguen como incidencia no bloqueante anterior. No se abrió una ruta indiscriminadamente para ocultarlos.
- Resultado: **3.302.921 bytes**, SHA-256 **`f016ec23283322a12db18761301f35bed155bfdaa958ed7f5bcb46ffe7f1eb7b`**, idéntico al MP3 descargado/decodificado ya acreditado. Se reutiliza esa validación de audio; no se declara una nueva descarga por botón ni un segundo ffprobe en esta intervención.

## Recursos y límite restante

Broker efectivo **512 MiB / CPU200 % / 128 tareas**, sin ampliación. Muestreo cgroup cada 2 s:

| Medida | Apertura + observación | Render/persistencia/cierre |
|---|---:|---:|
| Broker CPU máxima muestreada | 100,3 % | 100,2 % |
| Broker memoria current máxima | 511,4 MiB | 512,0 MiB |
| Broker eventos max | 0→183 | 183→3.589 |
| OOM / OOM kill | 0 / 0 | 0 / 0 |
| Worker memoria peak | 113,9 MiB | 194,0 MiB |
| Worker CPU máxima muestreada | 82,8 % | 55,6 % |

`memory.peak` del broker llegó a 514,5 MiB; es el contador cgroup, no una ampliación de MemoryMax. Falta separar RSS/caché de archivos durante el pico; no se concluye que el heap requiera más RAM. Disco final: **16,5 GiB libres**.

Companion y descendientes directos, 80 muestras de ps cada ~2 s: máximo observado **286,9 % CPU** y **1.288,5 MiB RSS**; no incluye nietos ni garantiza capturar picos breves. Mac observado: 8 CPU lógicas / 32 GiB. No se aumentó CPU/GPU/RAM.

Contadores de red **de toda la VM**, no atribuibles exclusivamente a JM: apertura/observación RX 530.115.883 B / TX 17.732.148 B; render/cierre RX 1.285.353.645 B / TX 5.023.320 B. IO broker del segundo intervalo, dispositivo 8:0: lectura 750.321.664 B / escritura 1.422.340.096 B. No confundirlos con el MP3 subido desde el Mac.

**Cuello pendiente concreto:** el arranque del worker todavía hidrata `config.last_project_path` en `DemoBroker.demo_start`, aunque después se abra Music. Se observó material del vídeo activo ajeno a esa operación además del PCM solicitado. No se retiró esa protección de recuperación de Stage sin una prueba específica de arranque frío de vídeo. Junto a la serialización de lecturas Owner y la presión de memoria, impide dar por conseguido <10 s o «cero recuperación innecesaria» global. La selección exacta de las peticiones Music sí está corregida. No se cambia esta limitación por más hardware.

No se activa preparación especulativa: preparar otra canción cambia/elimina la preescucha global actual y puede romper los alias de la mezcla en uso; tampoco hay margen acreditado de memoria/cola para anticipar todo un concierto. Reutilización validada sí; prefetch sin beneficio medido, no.

## Pruebas y aceptación

**110 tests Python + 4 subtests PASS en Mac y Linux; 14 tests JS PASS en Mac y Linux.**

```text
python -m pytest -q tests/test_mixer_preview_cache.py tests/test_full_session.py tests/test_r2_draft_gateway.py tests/test_r2_workspace_lifecycle.py tests/test_native_owner_workspace_gate.py tests/test_r2_owner_ipc.py
node --test tests/mixer-cold-reuse.test.cjs tests/jm-local-mixer-compatibility.test.cjs tests/full-session-resume-readiness.test.cjs
```

Son pruebas focalizadas, con dobles explícitos para transporte/aislamiento; la aceptación Brave/R2/Companion descrita arriba es real. Las regresiones nuevas incluyen worker **sin** cliente R2, archivo equivocado/Owner ajeno, alias, sustitución por symlink, PermissionError, cache key/tipos/audio/intervalo cambiados, plan remapeado a nuevo job y estados de progreso. Una comprobación auxiliar de app completa en el venv Mac no arrancó porque ese checkout no tiene Engine; no se cuenta como PASS ni motivó instalar dependencias globales.

La lectura visual se limitó a la ventana Montara existente; cuando el control seguía otra ventana se interrumpió la acción. Los tiempos se registraron dentro de la página y no incluyen las demoras de captura nativa.

## Activación, incidencias y rollback

La aceptación fría detectó un defecto de los primeros candidatos: se había supuesto que el worker tenía cliente R2. `64d6e3c/50dd1a7` no son referencias de rollback. Se volvió a `0297cb5` y se corrigió el broker. La regresión de topología real quedó añadida.

La construcción inicial de `b532523` se interrumpió por un directorio de evidencia ausente. Una activación posterior falló y ejecutó reversión automática a 0297; salud 200 confirmada. No se afirma cero interrupción pública medida. El constructor final publica sólo después de verificar contenido/inventario como usuario sin privilegios, y la activación vuelve a comprobar el inventario completo **antes** de parar servicios. El artefacto parcial no es un release válido.

Release final 31b3a18: backup consistente de cinco SQLite, configuraciones JM y cuatro metadatos críticos; cero reservas antes de activar portal/broker coordinadamente; inventario de 3.091 entradas verificado. Credenciales sólo en broker; PrivateNetwork/DynamicUser y límites conservados.

Rollback preparado y **ejecutado durante esta intervención** a **0297cb5**, compatible con los objetos R2 nuevos: cerrar por Owner, confirmar stopped/PID0/cgroup vacío, restaurar únicamente las configuraciones JM respaldadas, comprobar inventario/pins y salud HTTPS. Nunca restaurar DB antiguas ni borrar/recrear objetos R2. No usar un runtime anterior a las rutas Owner/R2 compatibles.

Cierre final gen58: stopped, PID0/cgroup ausente, cero reservas, cero medios gestionados locales y temporales R2. Trece mezclas/dos resultados del original y su JSON idénticos; copia con trece mezclas/un resultado; Resume latest devuelto al original.

[Evidencia numérica saneada](evidence/20261213/jm-mixer-brave-20261213.json). Los logs privados, muestras completas y backups permanecen en el runbook privado del operador.

**Continuación exacta:** separar el contexto de arranque Music del vídeo activo dentro de los mecanismos existentes, probar esa modificación con una regresión focalizada de reapertura Stage y volver a medir únicamente la apertura fría. Perfilar memoria file/anon durante esa operación antes de paralelizar R2. No iniciar cambios pendientes de Engine ni trasladar el candidato a MAIN/Core.
