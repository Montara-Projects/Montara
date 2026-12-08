# MONTARA GOLDEN REFERENCES

Auditoría histórica documental — 29 de noviembre de 2026 (Europe/Berlin).
Rama: `audit/golden-references-20261129`. Base de auditoría: Montara `7113fd2801558cc31bf9b2c1bfab360c7faa40ca`.

## Conclusión

No existe evidencia examinada de **una única versión que certifique todos los módulos**. La mejor referencia conjunta de Montara V1 es **`67f7f35` + Engine `9af275b` + Mixer `f15ff91`**, con seis jobs E2E Linux SUCCESS. Para audio real, la aceptación de **24 mezclas/MP3 de #317** es más representativa que el fixture CI. Para recuperación de audio, la aceptación humana **#379/#384** es específica y posterior. Para multicanción con movimientos 360, conservar **`0dfd083`**, con un bloqueo de fuente Engine pendiente. **Captions manuales funcionales no equivalen a Whisper leyendo canciones completas.**

Este catálogo no propone restaurar un checkout antiguo sobre JM: las versiones históricas son referencias de comportamiento y donantes selectivos. Las mejoras de JM quedan para una fase posterior, conforme a la aclaración del propietario. No se ha ejecutado código de producto, instalado paquetes, renderizado, lanzado baterías, ni modificado servicios o despliegues durante esta auditoría.

## Cómo interpretar la evidencia

- **CI-E2E:** estado, SHA, jobs y, donde se indica, logs de GitHub Actions consultados directamente. Se inspeccionó el código del harness para conocer lo que realmente prueba.
- **HUMANO:** aceptación explícita publicada por un responsable/propietario. No es una nueva prueba efectuada durante esta auditoría.
- **LAB-REPORTADO:** informe previo con resultados concretos; sin nueva ejecución ni inspección de sus archivos privados.
- **DONANTE:** código útil o pruebas focalizadas; no alcanza por sí solo aceptación de producto.
- Un job Engine verde puede ejecutar una selección, no toda la batería upstream. Un build o release verde no prueba el recorrido del usuario. Un PR merged no acredita despliegue.
- Las ramas pueden avanzar. **El SHA completo manda**; los tags `reference/*` existentes se conservan sin retag ni cambios.

## Mejores referencias por módulo

| Módulo | Primera referencia a conservar | Evidencia acreditada | Límite principal |
|---|---|---|---|
| Stage completo | G01 `67f7f35` / Engine `9af275b` | CI: render, cambios de planos, recuperación; seis jobs verdes | Fixture sintético; no Google real en esa CI |
| Stage + Push LAB-JM actual | G14 `19b7c98` / Engine API `83e7088` / renderer `5e8e4f3` | A–D aceptación humana; E: proyectos/editores, 17 HTTP200 y hashes de resultados existentes | Mac/Companion; Stage final local, no archivado R2 certificado |
| Stage Windows real | G03 MAIN `61a57fd`, Companion Engine `9af275b` | HUMANO: importación→sync→edit→render→MP4 visible y audible | Un caso; QA local, no instalador comercial certificado |
| Push completo | G01; G02 PR #9 como referencia anterior independiente | CI: Reel 30 s 1080×1920, cambios de planos, captions manuales, descarga y decode | No valida cualquier concierto ni reconocimiento automático de letra |
| Captions | G01 y G04 `f819e7d`; editor `7c4aca6` como donante | CI: texto, estilos, distribución, composición MP4 y reproducción | No certifica paridad píxel a píxel de todos los efectos |
| Whisper | G04 habla sintética / Backstage `9c989ad` como referencia acotada | Pipeline real sobre voz sintética; selftest de paquete reporta transcripción | **Ninguna referencia certifica letra completa de canto mezclado ni precisión WER** |
| Zoom, encuadres, 360 | G04; G05 PR #152; G10 PR #117/#116 | CI 360 Mac/Windows, movimiento por toma y caché; fuentes custom POV | No sumar estos gates como si fueran una misma versión integrada |
| Multicanción + 360 | G06 `0dfd083` | LAB reportado: dos MP4 de 91 s, máster/edición/movimiento independientes | Engine fijado no resoluble en GitHub consultado; sin E2E HTTPS acreditado |
| Music/Mixer real | G07 #317 + `bc8f2dd`, donantes `4309f43`/`21f4d96` | HUMANO: 24 MP3 y 24 mezclas guardadas | El runtime incluía overlays; un tag aislado no reproduce todo |
| Recuperación de proyectos | G01 vídeo; G08 #384 audio | CI recovery vídeo + HUMANO Save→Close→Reopen→Edit/Play audio | No certifica Master-only, Full Session ni migraciones históricas |
| Companion | G03 Windows; G09 #260 Exports; G11 HTTPS #264 | HUMANO Windows; E2E Mac aislado; MP4 HTTPS 5 s con identidad sintética | Plataformas, transporte y autorización son gates distintos |

## G01 — Mejor baseline conjunto de Montara V1 (CI-E2E)

- **Repositorio:** [Montara-Projects/Montara](https://github.com/Montara-Projects/Montara).
- **Rama histórica:** `fernando/main-engine-9af-h4-integration-20261120`.
- **Commit probado:** [`67f7f35d9008997aaa155838616b38793830a4f4`](https://github.com/Montara-Projects/Montara/commit/67f7f35d9008997aaa155838616b38793830a4f4). **PR [#287](https://github.com/Montara-Projects/Montara/pull/287)** merged; merge `61a57fd9ad46df4a8cfc0ae9c3b270b28119e009`.
- **Engine:** `9af275b18535005e36bd289a68ceb4a1d2f6c506` (zucker_videos, [PR #76](https://github.com/amehcgracia-byte/zucker_videos/pull/76), abierta al corte). **Mixer:** `f15ff91c1b80fc5f157099dcd9451d958d553ae6`. Ambos gitlinks leídos directamente.
- **Prueba:** [run 44648721758](https://github.com/Montara-Projects/Montara/actions/runs/44648721758), 20/11: **6/6 SUCCESS** — Stage, Push, Mix, Session, Engine y private-container. Metadatos de jobs y cinco logs consultados.
- **Resultados de logs:** Stage **80,033333 s / 1920×1080**; Push **30 s / 1080×1920 / captioned=true**; Mix **80,033333 s / 1920×1080 / master song-001.mp3**; `frames_swapped=true` en los tres. Session declara dos mezclas locales `local:true`, máster automático con dos stems y recuperación/cierre de sesión/segundo usuario en dashboard.
- **Engine seleccionado:** **226 PASS**, 17 módulos; NO toda la suite de zucker_videos. [Job con comando y resultados](https://github.com/Montara-Projects/Montara/actions/runs/44648721758/job/135997888459).
- El [harness exacto](https://github.com/Montara-Projects/Montara/blob/67f7f35d9008997aaa155838616b38793830a4f4/tests/e2e_journey.py) descarga el MP4, ejecuta ffprobe y decodificación completa, y para Stage comprueba recuperación tras borrar la memoria de edición del navegador y recargar. En Push introduce dos frases **a mano**: no pulsa Read lyrics.
- **Conservar porque:** es el baseline combinado con evidencia CI más sólida encontrado. Comparar contra él antes de atribuir una regresión a versiones anteriores. No extrapolar cuentas Google reales, condiciones WAN, calidad de originales en todos los modos ni Windows/Mac a partir de CI Linux.

## G02 — Baselines anteriores independientes: Push, originales y Session

| Repositorio / rama / PR | Commit probado / pines | Evidencia y motivo | Limitaciones |
|---|---|---|---|
| Montara / `claude/recover-lost-work` / [#9](https://github.com/Montara-Projects/Montara/pull/9), merged | `a683bb2e91b6e574b030d00f697e41ca3e67c71f`; Engine `c89e7791ff6200e29c4281b79e84307277f9527f`, Mixer `c7a46a6d8388c6e0703ef54983f2d627ea189f32` | [Run 40924622859](https://github.com/Montara-Projects/Montara/actions/runs/40924622859): 5 jobs SUCCESS. PR documenta Stage 20 cortes, Push 17/captions y Mix 23; capturas revisadas entonces. Rescate explícito de branding, cadencia y rotación musical | La fixture no tiene músicos nombrados: no prueba visualmente la rotación por persona. Diez fallos esféricos heredados documentados; Session no ejecutada por el autor local aunque el run CI sí contiene su job verde |
| Montara / `codex/video-light-controls` / [#67](https://github.com/Montara-Projects/Montara/pull/67), merged | `c7efaa6f6cc8e8aa32f37b34c743f34abc89be6f`; Engine `5877eacba238b610359a754ffd1d34fba50e03d4`, Mixer `f15ff91` | [Run 41558675123](https://github.com/Montara-Projects/Montara/actions/runs/41558675123): 5 jobs SUCCESS. [Informe](https://github.com/Montara-Projects/Montara/blob/67f7f35d9008997aaa155838616b38793830a4f4/docs/STAGE_LIGHT_AND_NATIVE_EXPORT_059.md): navegador→Companion→original, comparación 1080p vs copia 720p, Range y dos POV 360 | Stage/Montara o sin logo; Push/Show/logo propio fuera de esa ruta nativa. SDR, no certificación HDR/Log ni canción completa humana. 22 fallos Engine heredados entonces |
| Montara / `codex/067-360-proxies` / [#85](https://github.com/Montara-Projects/Montara/pull/85), merged | `d1cc1489b9b281a10b1a3aeaf33266e9164a7bc1`; Engine `4f481002950a9dd1488957cac0214d5a0759c909`, Mixer `f15ff91` | [Run 42208713929](https://github.com/Montara-Projects/Montara/actions/runs/42208713929): 5 jobs SUCCESS. Session vídeo escoge segunda canción, espera aceptación Mixer, conserva −6 dB y produce master con ambos tonos. Proxies equirectangulares 2048×1024 | No confundir selección de una canción con proyecto multicanción completo. Full Engine no verde |
| Montara / `claude/local-mix` / [#59](https://github.com/Montara-Projects/Montara/pull/59), merged | `15603203042d6d6ea6f80aaeeb6175808e722adf`; Engine `ff9baf45aef07f0e9f16c489cf5cbd15acbd1b2f`, Mixer `2c0c07cdb77a2ec33800a0ea52f15d994f860c1e` | PR: mezcla local vs servidor bit-identical, dos canciones con `local:true`, instalación Linux real, 20 s MP3 en 3,8 s | No prueba Mac; timings de ese caso, no promesa de rendimiento general |
| Montara / `codex/session-progress-tags` / [#64](https://github.com/Montara-Projects/Montara/pull/64), merged | `9cca06f58dab525d4ea5982f5315176ff46adf9b`; mismos pines que #59 | PR documenta Session macOS real, progreso y playback solo tras descarga íntegra; hash audio MP3 preservado tras retagging | LAB reportado por PR, sin nueva ejecución ni revisión aquí de los MP3 |

## G03 — Stage y Companion en Windows real (HUMANO)

- **Repositorio/rama/PR:** Montara, `fernando/windows-main-companion-origin-20261120`, [#288](https://github.com/Montara-Projects/Montara/pull/288), head `7fb31257963355b205f2bb99357254de371e33c8`; el punto contractual es MAIN `61a57fd` y renderer Engine `9af275b`.
- **Evidencia primaria:** [#265, comentario 7042738723](https://github.com/Montara-Projects/Montara/issues/265#issuecomment-7042738723) y [confirmación #216](https://github.com/Montara-Projects/Montara/issues/216#issuecomment-7042756564), 20/11. Google real→proyectos→import→sync→Edit/Save→Companion Windows 0.6.10/Python 3.11.9→MP4; Fernando confirma imagen y sonido correctos. Renderer local actualizado de b867 a 9af de forma reversible.
- **Baseline humano anterior:** tag `reference/fer-stage-windows-2026-11-17` → `457eebfc1bfed2895fda4be79f635953d56d79ea`; PR [#242](https://github.com/Montara-Projects/Montara/pull/242)/[#250](https://github.com/Montara-Projects/Montara/pull/250), Companion Engine `b867b3c72af8fe4685b487bcf1e09ffcc2a7c82b` distinto del pin del servidor. [Runbook](https://github.com/Montara-Projects/Montara/blob/1b3f432682893f3f248e86c68fa1cc60666a4423/docs/lab/LAB_FER_STAGE_WINDOWS_E2E_BASELINE_2026-11-17.md).
- **Limitaciones:** el runbook anterior declara salida desde copias pequeñas; NO certificar original-quality ni copiar su Engine al servidor. La prueba posterior no equivale a aceptación de todos los formatos, multicanción, Mac, instalador firmado ni auto-update.
- **Conservar porque:** acredita uso humano online real y una combinación Windows compatible, más allá de fixtures.

## G04 — Editor original: diez recorridos Mac/Windows; Captions y Whisper separados

- **Repositorio:** zucker_videos. **Commit:** [`f819e7dc32294ac848a6e40892cd8e955487e2d6`](https://github.com/amehcgracia-byte/zucker_videos/commit/f819e7dc32294ac848a6e40892cd8e955487e2d6), rama del run `codex/show-texture-placement-audio`; [PR #44](https://github.com/amehcgracia-byte/zucker_videos/pull/44), cerrada sin merge. El head actual del PR es distinto del SHA probado.
- **Prueba directa:** [run 41797641824](https://github.com/amehcgracia-byte/zucker_videos/actions/runs/41797641824), dos jobs SUCCESS (`windows-latest`, `macos-15`). Cinco recorridos por OS: youtube/Stage, reel, medley, 360 y backstage. Log Mac consultado: los cinco `passed:true`, `browser_player_loaded:true`; Reel además `caption_composition_verified:true`.
- El [workflow exacto](https://github.com/amehcgracia-byte/zucker_videos/blob/f819e7dc32294ac848a6e40892cd8e955487e2d6/.github/workflows/application-audit.yml) exige al final que los cinco reportes existan y pasen: los `continue-on-error` intermedios sirven para recoger todos los resultados, no sustituyen el gate final.
- El [harness](https://github.com/amehcgracia-byte/zucker_videos/blob/f819e7dc32294ac848a6e40892cd8e955487e2d6/tools/qa/application_journeys.py) comprueba audio/vídeo, decode completo y reproducción. Reel escribe captions manualmente; Backstage usa voz sintetizada por `say`/System.Speech. **No mide exactitud de letra cantada ni WER**.
- **Whisper donante específico:** rama `codex/backstage-audit-polish`, [PR #40](https://github.com/amehcgracia-byte/zucker_videos/pull/40), `9c989ad8f4f764ce5e4522acc036485ba6d84ed0`: modelo/idioma/glosario viajan por el wizard real. [Informe de paquete](https://github.com/amehcgracia-byte/zucker_videos/blob/9c989ad8f4f764ce5e4522acc036485ba6d84ed0/docs/BACKSTAGE_AUDIT_2026-10-17.md) reporta selftest nativo macOS 2.6.6 con transcripción, pero no Backstage completo en ese selftest ni Windows; 25 fallos Fast heredados explícitos.
- **Editor de captions Montara:** `7c4aca6e445a12d401efe93e879c0bdce6c55142`, controles por caption, color/font/size/effect y drag/resize; referencia de fuente, no aceptación independiente de Whisper.
- **Conservar porque:** excelente oracle funcional multiplataforma del editor y composición. Reutilizar contratos y tests selectivos, sin importar toda una rama Show ni reemplazar autenticación/Owner.

## G05 — Aislamiento de tomas, zoom y movimiento 360 (CI-E2E acotado)

- **Montara:** rama `integration/jm-motion-native-cache-20261109`, [PR #152](https://github.com/Montara-Projects/Montara/pull/152), **`bdcd2784e4717e520c61db2cbfa6b11f28463ce4`**, abierta. Integra #149 y #151: encuadre solo de toma, `Movimiento` boolean, caché persistente 360 y fases reales de preparación. Engine fijado `e07970e2eb9cbca5ddfb6abcf91725459de1a601`, asociado a [#69](https://github.com/amehcgracia-byte/zucker_videos/pull/69); no aplicar su pin antiguo encima del actual.
- **Prueba:** [run 42706020212](https://github.com/Montara-Projects/Montara/actions/runs/42706020212) figura SUCCESS en el listado histórico consultado. Para el gate posterior single-shot, preferir G01 con Engine `9af275b`, PR Montara [#282](https://github.com/Montara-Projects/Montara/pull/282), [diagnóstico #254](https://github.com/Montara-Projects/Montara/blob/67f7f35d9008997aaa155838616b38793830a4f4/docs/integration/ISSUE254_ENGINE_PARITY.md): 226 tests seleccionados, guardas de cabeza y paridad de frames.
- **Limitaciones:** un recorrido Stage verde no certifica todos los keyframes. #252 documenta Chromium aislado con cero miniaturas ajenas cambiadas, pero [LAB-JM servido quedó BLOCKED](https://github.com/Montara-Projects/Montara/issues/252#issuecomment-6943101965) en la evidencia de 17/11. No convertirlo en PASS servido.
- **Conservar porque:** protege decisiones por toma frente a propagación global, flexibilidad de zoom y campos de movimiento en recetas nativas.

## G06 — Dos canciones y dos movimientos 360 en un proyecto (LAB-REPORTADO; recuperación incompleta)

- **Repositorio/tag:** Montara, [`reference/multisong-360-lab-2026-11-16`](https://github.com/Montara-Projects/Montara/tree/reference/multisong-360-lab-2026-11-16); **`0dfd0837c4cac965991da2731c8728f7ac780484`**. GitHub asocia el commit a [PR #264](https://github.com/Montara-Projects/Montara/pull/264), abierta: esa asociación no prueba que su head actual sea el candidato.
- **Pines leídos del árbol:** Engine `34c338d6d12e5d91e76b95e3e147714ea896cdf9`; Mixer `f15ff91c1b80fc5f157099dcd9451d958d553ae6`. El historial público incluye `4992d76` (controles keyframes) y `e0b8cd6088fea2961d9bf7cd73e3b3fe0808b316` (portal).
- **Evidencia:** [informe JM #216](https://github.com/Montara-Projects/Montara/issues/216#issuecomment-6929181649): 45 pruebas audiovisuales Linux; 182 s→dos MP4 de 91 s, dos másteres, persistencia, descargas y keyframes independientes. Es evidencia reportada, no un run audiovisual nuevo.
- **Bloqueo verificado:** API de zucker_videos no resuelve `34c338d` (HTTP 422, commit no encontrado); tampoco se resolvió el Stage citado `79902b0` en Montara. El listado Actions por SHA `0dfd083` devolvió cero runs. **No declarar clon reproducible completo**, ni pérdida definitiva: pueden existir fuentes en copias/artefactos autorizados. Debe recuperarse primero la fuente exacta, no sustituirla por otro Engine.
- **Conservar porque:** es el contrato funcional más completo encontrado para multicanción + 360; no acredita HTTPS Google real ni su integración en main.

## G07 — Music/Mixer: 24 resultados reales aprobados (HUMANO)

- **Repositorio/rama:** Montara, `fix/main-saved-mix-preview-pan-parity-20261120`, [PR #315](https://github.com/Montara-Projects/Montara/pull/315), abierta; fuente definitiva aprobada **`bc8f2dd8c000b578bc6aa393fab8aa045b23fa95`**. Engine `9af275b`, Mixer **`f15ff91c1b80fc5f157099dcd9451d958d553ae6`** (ZuckerMixer, `master`/commit de referencia, no asumir HEAD actual).
- **Prueba humana:** [#317](https://github.com/Montara-Projects/Montara/issues/317), 21/11: detección/revisión, faders/mute/pan/EQ/FX, guardado, preescucha, render y descarga; **24/24 MP3 / 24 mezclas guardadas**, ~241,7 MiB. [Confirmación #216](https://github.com/Montara-Projects/Montara/issues/216#issuecomment-7061137814).
- [Registro técnico #317](https://github.com/Montara-Projects/Montara/issues/317#issuecomment-7061179025): JS de `bc8f2dd` idéntico al overlay MAIN aprobado; copia a JM no es nueva aceptación humana JM. Donantes preservados: `21f4d9672d5b63d621fcc6623ac6086d1330a174`, `4309f433dc1c98c18075c5d567a1bfe75efa5bb8`, `fd0722dbe0ac695df7033d1edf548d4e3edff352`.
- **Paquete posterior:** PR [#382](https://github.com/Montara-Projects/Montara/pull/382), rama `release/main-jm-approved-mixer-20261122`, head `20a201d257f8c720d3c3c608b050b18cdcae5636`, merge **`3862f60282617f1b55a035e25364ec865869072d`**. Preserva selección por canción, canales/roles y proyectos; no copiar toda la UI JM sobre MAIN.
- **Limitaciones:** latencia de preescucha tras Save mix pendiente #316; aceptación ligada a runtime con overlays, no a un tag autosuficiente. No acredita Stage ni detección automática perfecta de voces o instrumentos.
- **Conservar porque:** el caso humano real más amplio para audio; evita confundir éxito sintético con 24 entregas utilizables.

## G08 — Guardar y reabrir audio sin volver a subir (HUMANO)

- **Montara:** rama `feat/jm-audio-projects-379`, [PR #384](https://github.com/Montara-Projects/Montara/pull/384), abierta; fuente desplegada **`736eee61b1ebdd89910642462ed371c04445275e`**, head de corrección de inventario `4fd72bf195ae3a2f1bb2f7ea1e6bdae50caf1355`; tag `reference/jm-audio-projects-source-2026-11-23`.
- **Evidencia:** [aceptación #379, comentario 7090781415](https://github.com/Montara-Projects/Montara/issues/379#issuecomment-7090781415): Audio Save→Close→Your Projects/Audio→Reopen→Edit/Play, pistas/faders/pan/FX conservados sin reimportar. Fuente y overlay revisado eran necesarios; el hash de Git solo no describe el servicio completo.
- **Limitaciones:** no afirmar Master-only, Full Session, proyectos legacy, MAIN, Windows ni reinicio del broker en esa prueba humana.
- **Conservar porque:** referencia concreta de persistencia utilizable; el estado draft del PR no borra una aceptación documentada del runtime aislado.

## G09 — Companion: Exports, nombres y resultado recuperable (CI/LAB)

- **Montara:** rama `feat/jm-companion-exports-251`, [PR #260](https://github.com/Montara-Projects/Montara/pull/260), abierta; **`1b7271db659d7d4a9b495e8ce1e53fb60845198a`**.
- **Alcance:** un único MP4 en `Exports/`, publicación sin sobrescritura, `request_id` idempotente, estado terminado/archivo confirmado, Open folder/View/Download, validación de origen y proyecto; mantiene resultado si falla publicación posterior.
- **Evidencia:** PR documenta **29 pytest + 13 Node**, render real aislado 1080p y E2E Chromium Mac con descarga byte-idéntica, reapertura y Exports. Son resultados reportados. [Actions Windows aislado 44434005168](https://github.com/Montara-Projects/Montara/actions/runs/44434005168) SUCCESS en el listado consultado; no sustituye aceptación nativa humana Explorer.
- **Limitaciones:** diálogo de carpeta preseleccionado en la prueba; Finder/Explorer nativos y publicación Windows requieren comprobar el gate humano correspondiente. No fusionar #260 automáticamente.
- **Conservar porque:** contrato de salida local claro y seguro, reutilizable sin un segundo renderizador.

## G10 — Donantes de producto y aceptación 360 posterior

| Referencia Montara | Rama / PR | Conservar | Evidencia / límite |
|---|---|---|---|
| `b01f2bae962a3b12ba921503094500ff5ce12037` / tag `reference/stage-custom-360-source-2026-11-08` | `codex/custom-360-pov-original-reconnect`, [#117](https://github.com/Montara-Projects/Montara/pull/117), merged; Engine `0dde76ff5acdfe982a97b53a556a6973a908282b` | Hasta 16 POV con nombre, geometría y reconexión de originales inequívoca | PR inicial decía CI/render pendientes. [#356 aceptación humana](https://github.com/Montara-Projects/Montara/issues/356#issuecomment-7090461556) acredita preview 360 posterior, no export máximo de este commit antiguo |
| `ec78ce49b653899f16905937365a76ee045154ad` / tag `reference/stage-bookends-speed-source-2026-11-08` | `codex/stage-bookend-speed-quality`, [#116](https://github.com/Montara-Projects/Montara/pull/116), merged; Engine `49feee8d000d6193d28b68aab1962d3c0d444d30` | Logos transparentes/bookends, velocidad por toma, intermedio 360 de mayor resolución | Código y contrato, no gate humano exhaustivo de todas las combinaciones |
| `69bd9b7daf2cd24f997ea73adb9f538c16d3844f` / tag `reference/stage-single-shot-source-2026-11-10` | Fuente strict-one-shot / [#209](https://github.com/Montara-Projects/Montara/pull/209); Engine `4975144c5ed96575231ffc6c9d5ce50fb9fa913a` | Aislamiento, vistas y actualización acotada de miniaturas | Preferir correcciones posteriores de G01; no downgrade de Engine |
| `79a399b5a99899262f013074b47cb5b0e1f7d9f8` / tag `reference/standalone-mastering-source-2026-11-07` | Fuente standalone mastering; PR de origen no resuelta en esta pasada | Recuperación de mastering por historial sin duplicar trabajo | Catálogo previo identifica RPC Owner faltante; no asumir que funciona en web privada |

## G11 — Companion saliente HTTPS (LAB-REPORTADO, no producción)

- **Montara:** rama `feat/jm-work-outbound-companion`, [PR #264](https://github.com/Montara-Projects/Montara/pull/264), abierta. **Commit histórico verificado en API:** [`f569c142d60741fd3ab2103ad7a313b2cfe34b4b`](https://github.com/Montara-Projects/Montara/commit/f569c142d60741fd3ab2103ad7a313b2cfe34b4b).
- [Informe #216](https://github.com/Montara-Projects/Montara/issues/216#issuecomment-6957623448): Brave aislado, invitación→presencia firmada→MP4 5 s H.264/AAC 1080p→descarga HTTPS, SHA y decode completos, Engine `34c338d`; sesión sintética y TLS de prueba.
- **Alerta:** head actual del PR es `d9ba79e2c23f588082e960a5823b12b3beb267f5`; su descripción presenta un prototipo de tres tests con bearer reutilizable y pasos de seguridad pendientes. **No atribuir al head actual la aceptación del commit histórico** sin comparar árboles/ancestralidad. También afecta el bloqueo de fuente Engine de G06.
- **Conservar porque:** demostró el transporte sin localhost en el navegador. No certifica Google real, instalador, llavero, rotación, cancelación activa ni aislamiento completo productivo.

## G12 — JM reciente y Core V2: candidatos, no sustitutos de los golden

- **JM consolidado:** [PR #422](https://github.com/Montara-Projects/Montara/pull/422), rama `fix/jm-consolidated-music-20261126`, `8d4de95f8c910c6b4c20494a8ea376689658c58f`, Engine `9af275b`/Mixer `f15ff91`. Reúne #420 ingest y #421 Mixer/proyectos. [Run 45900372144](https://github.com/Montara-Projects/Montara/actions/runs/45900372144): Stage/Push/Engine/private-container SUCCESS, **Session y Mix FAILURE**. Log Session: `test_local_plan_and_result_endpoints_and_render_skips_local_songs` obtiene 404 en vez de 200 y `test_results_wait_for_complete_mp3_and_keep_players_across_polls` falla; balance **2 failed / 524 passed / 4 skipped / 135 subtests passed**. Mix agota 600 s esperando Cameras/Making/Mix. Son fallos observados, no causas raíz ya resueltas. Pruebas Owner focalizadas e informe Stage Linux no convierten el conjunto en E2E verde.
- **Corrección de gate Session:** [#416](https://github.com/Montara-Projects/Montara/pull/416), `c894bd586a73da4285423ce674b741319a859b93`, rama `docs/jm-core-v2-product-415`. Su descripción explica permiso real `local-network-access`, no timeout aumentado. [Run 45721038273](https://github.com/Montara-Projects/Montara/actions/runs/45721038273) mantiene **Session FAILURE** con otros cinco jobs verdes. El log falla con **`Please use browser.new_context()`** en el paso de mezcla/progreso/playback; no es prueba de que siga fallando exactamente la espera antigua de `montaraCompanion.info`. Revisar ese contrato del harness antes de integrarlo; no presentarlo como aceptación cerrada.
- **Push identidad/FFmpeg reciente:** Montara `8ee14133b335a6d1ad712acaecf3bac76b55c9ee`, rama `fix/jm-push-export-20261128` (confirmar ref remoto si se reutiliza), Engine `2afcb03983fb1717eca135bf541e2385ab8d7cc6` en `fix/jm-push-source-identity-20261128`, sin PR de esta intervención. Hijo test-only `32970d46c4dd9cff431e7225ff6ce2efc9facc2e`: [CI Engine 46183060842](https://github.com/amehcgracia-byte/zucker_videos/actions/runs/46183060842) Fast y Slow FAILURE. Existieron pruebas locales/acotadas previas, pero esta auditoría **no certifica el download/MP4 final del concierto ni suite upstream verde**.
- **Core V2:** Montara-Core, rama `archi-001/pilot-fixture`, [PR #21](https://github.com/Montara-Projects/Montara-Core/pull/21), commit `cb23bfa8c01c61efec242847e225028b20ba9070`, integrada junto con #22/#23. [Run 46205611559](https://github.com/Montara-Projects/Montara-Core/actions/runs/46205611559) `engine-linux` SUCCESS; [smoke main 46205786396](https://github.com/Montara-Projects/Montara-Core/actions/runs/46205786396) SUCCESS. Artefacto `h2-engine-quality-report` disponible al consultar. Es una referencia del nuevo slice/browser/worker/Engine, **no demuestra Stage/Push/Mixer/Whisper de V1 completos** y no autoriza cambiar la arquitectura JM.

## Releases, ramas y preservación ya existente

- **Montara:** API devuelve **0 releases** y **13 tags**, todos `reference/*`; no inventar una release comercial a partir de esos tags.
- **Engine:** 8 releases publicadas. Destaca [v2.6.16](https://github.com/amehcgracia-byte/zucker_videos/releases/tag/v2.6.16), tag en `990d426d12d3598153875e2b9e60ec953cb06cff`, [build 39678561232](https://github.com/amehcgracia-byte/zucker_videos/actions/runs/39678561232) SUCCESS. Buen ancla de distribución Show/editor de escritorio; build no certifica todos sus módulos ni web Owner.
- **Mixer:** 29 entradas de release, **13 publicadas / 16 drafts**. [v2.8.13](https://github.com/amehcgracia-byte/ZuckerMixer/releases/tag/v2.8.13) publicada; `target_commitish=master` NO identifica por sí solo el árbol empaquetado. Para integración Montara, priorizar pin `f15ff91` y evidencia G07; no el número mayor o un draft.
- Reutilizado el [catálogo previo `docs/lab/REFERENCE_RELEASES.md` en `7d18b1e`](https://github.com/Montara-Projects/Montara/blob/7d18b1e15ea153602b6614424cbb5fd0664fa7a5/docs/lab/REFERENCE_RELEASES.md), que no está en la base main auditada. Sus tags preservan fuentes, no un backup de runtime completo. No se han creado/movido tags ni fusionado aquella rama.

### Inventario de los 13 tags existentes (API GitHub)

| Tag | Commit exacto | Uso |
|---|---|---|
| [`reference/standalone-mastering-source-2026-11-07`](https://github.com/Montara-Projects/Montara/tree/reference/standalone-mastering-source-2026-11-07) | `79a399b5a99899262f013074b47cb5b0e1f7d9f8` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/stage-single-shot-source-2026-11-10`](https://github.com/Montara-Projects/Montara/tree/reference/stage-single-shot-source-2026-11-10) | `69bd9b7daf2cd24f997ea73adb9f538c16d3844f` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/stage-custom-360-source-2026-11-08`](https://github.com/Montara-Projects/Montara/tree/reference/stage-custom-360-source-2026-11-08) | `b01f2bae962a3b12ba921503094500ff5ce12037` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/stage-bookends-speed-source-2026-11-08`](https://github.com/Montara-Projects/Montara/tree/reference/stage-bookends-speed-source-2026-11-08) | `ec78ce49b653899f16905937365a76ee045154ad` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/music-audible-mix-source-2026-11-20`](https://github.com/Montara-Projects/Montara/tree/reference/music-audible-mix-source-2026-11-20) | `21f4d9672d5b63d621fcc6623ac6086d1330a174` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/music-24-song-source-2026-11-21`](https://github.com/Montara-Projects/Montara/tree/reference/music-24-song-source-2026-11-21) | `4309f433dc1c98c18075c5d567a1bfe75efa5bb8` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/multisong-360-lab-2026-11-16`](https://github.com/Montara-Projects/Montara/tree/reference/multisong-360-lab-2026-11-16) | `0dfd0837c4cac965991da2731c8728f7ac780484` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/mixer-channel-groups-source-2026-11-20`](https://github.com/Montara-Projects/Montara/tree/reference/mixer-channel-groups-source-2026-11-20) | `fd0722dbe0ac695df7033d1edf548d4e3edff352` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/main-mixer-projects-2026-11-22`](https://github.com/Montara-Projects/Montara/tree/reference/main-mixer-projects-2026-11-22) | `3862f60282617f1b55a035e25364ec865869072d` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/main-mixer-package-2026-11-22`](https://github.com/Montara-Projects/Montara/tree/reference/main-mixer-package-2026-11-22) | `20a201d257f8c720d3c3c608b050b18cdcae5636` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/jm-consolidated-2026-11-26`](https://github.com/Montara-Projects/Montara/tree/reference/jm-consolidated-2026-11-26) | `8d4de95f8c910c6b4c20494a8ea376689658c58f` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/jm-audio-projects-source-2026-11-23`](https://github.com/Montara-Projects/Montara/tree/reference/jm-audio-projects-source-2026-11-23) | `736eee61b1ebdd89910642462ed371c04445275e` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |
| [`reference/fer-stage-windows-2026-11-17`](https://github.com/Montara-Projects/Montara/tree/reference/fer-stage-windows-2026-11-17) | `457eebfc1bfed2895fda4be79f635953d56d79ea` | Referencia de fuente; aplicar el alcance de G01–G12 o del catálogo previo |

## Vacíos y propuesta posterior para JM (sin implementación ahora)

1. **P0 — fijar manifiesto efectivo y final entregable de Push.** Comparar el JM realmente servido (portal, worker, Engine, Mixer y Companion) contra G01 y los arreglos recientes de identidad/recursos. La presencia de un MP4 o playback no sustituye descarga autenticada + SHA + ffprobe + decode. No degradar ni perder los fixes nuevos.
2. **P0 — cerrar Session/Mix del candidato actual.** Revisar los dos jobs rojos de #422 y Session #416; elegir el fix mínimo probado. No aumentar timeouts a ciegas ni confundir un permiso CI con una avería del Companion real.
3. **P1 — preservar audio/proyectos ya aceptados.** Comparar por módulo #315/#317, #382 y #384; muchos contratos ya existen en #422, por lo que no deben reimplementarse. Mastering standalone y rutas Owner requieren un gate propio.
4. **P1 — captions antes que promesas de Whisper.** Usar G01/G04 como oracle de edición, persistencia y composición. Medir lectura desde inicio/medio/final con audio autorizado y referencia humana; salida de una o dos palabras debe ser insuficiente y conservar captions. No hay golden de canto completo demostrada en esta pasada.
5. **P1 — 360 y multicanción.** Recuperar primero Engine `34c338d` y sus parámetros/manifiesto desde una fuente autorizada, luego contrastar semántica temporal por canción y campos de keyframes contra el Engine actual. No montar un pin ausente ni sobrescribir medios.
6. **P2 — salida Exports y Companion por SO.** Revisar #260 con Fernando, preservar colisiones/idempotencia/seguridad y validar la instalación exacta Mac/Windows por separado. No mezclar ramas completas ni sustituir Companion habitual durante la auditoría.

Cada incorporación posterior debe ser una PR pequeña con dependencia explícita, negativos de aislamiento, prueba del módulo y E2E del candidato combinado. La auditoría no ha evaluado el coste ni autorizado despliegue alguno.

## Cobertura y punto exacto de continuación

**Revisado directamente:** metadatos de cinco repositorios (Montara, zucker_videos, ZuckerMixer, Montara-Core y MONTARA-BRAIN); **433 PR** inventariadas (320/79/10/23/1), con lectura focalizada de cuerpos; **442 ramas** de los tres repositorios de producto; 34 tags; releases y Actions recientes/exitosas. Se inventariaron y filtraron los 229 comentarios disponibles de #216, con lectura focalizada de las evidencias y los hilos focalizados #265/#317/#379/#350/#373/#356/#252. No se afirma revisión exhaustiva de cada diff o cada comentario. MONTARA-BRAIN se usa como coordinación, no como producto renderizable.

**CI contrastado:** jobs de G01/G02/G04/U22 y candidatos recientes; logs de Stage, Push, Mix, Session y Engine de G01, job Mac de G04 y tres jobs fallidos #422/#416. No se han repetido tests ni revisado visualmente capturas nuevas. Las revisiones visuales históricas se atribuyen a sus autores. La API de artefactos devuelve **0 elementos** para los runs V1 principales consultados: sus vídeos/capturas no se descargaron ni se certifica que sigan recuperables; logs y metadatos sí se consultaron. El workflow del editor declara retención de siete días, pero una lista vacía no permite asegurar por sí sola el motivo de ausencia.

**Continuar, en este orden:**

1. GitHub Actions de #422 run **45900372144**, jobs **140184390071 Session** (falló `Montara regression tests`) y **140184390122 Mix** (falló `mix through the real interface`); #416 run **45721038273**, job **139579316289 Session** (falló `Companion mixing, live track progress and buffered playback`): logs ya recuperados: 404 de local-plan y assert de buffering en Session #422, timeout de entrada Mix #422, `Please use browser.new_context()` en #416. Comparar esos puntos con sus bases; no repetir la espera antigua de `montaraCompanion.info` como diagnóstico sin evidencia. No ejecutar baterías mientras la fase siga siendo auditoría.
2. `actions/workflows/393280796/runs?status=success&per_page=100&page=2` y página 3 (210 éxitos totales; primera página revisada), para completar el tramo anterior a los éxitos recientes. `actions/workflows?per_page=100&page=2` de Montara (109 workflows, primera página inventariada).
3. Resolver Engine **34c338d6d12e5d91e76b95e3e147714ea896cdf9** y diferencias entre `f569c14` y head actual de #264; no asumir equivalencia por pertenecer al mismo PR.
4. Obtener evidencia de precisión de Whisper sobre canto real, si existe, en ramas/artefactos de Caption/Backstage; no confundir voz sintética o warmup con reconocimiento de esa canción.
5. Solo en la fase de implementación acordada: inventario read-only del JM servido, propuesta de diferencias mínima y pruebas focalizadas antes del E2E combinado. No tocar MAIN/FER/Core ni datos reales para reconstruir un baseline.

El catálogo conserva hechos y límites; **“mejor referencia encontrada” no significa “versión perfecta” ni autorización para desplegarla**.

## G13 — LAB-JM Push real con R2 (aceptación 01/12/2026)

- Montara **7c2b6375927378567018667cc778565f84f29588**, rama `feat/jm-r2-private-media-20261130`; Engine **5e8e4f3c4061684b605db5621edc8147ae877d16**; Mixer **f15ff91c1b80fc5f157099dcd9451d958d553ae6**. Documentación **992c02a**. Sin PR nueva ni merge MAIN.
- [Evidencia #216](https://github.com/Montara-Projects/Montara/issues/216#issuecomment-7309131378): Brave público con Google real, concierto existente, seis cámaras, 21 tomas/20 cortes, 35 s; editor/preview/audio, 18 captions incrustados, Result y descarga real. H.264 1080×1920/AAC, ambos streams decodificados completos VM/Mac.
- SHA final `ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239`, 14.760.795 bytes; API/Brave/R2 y copia local coinciden. Cierre seguro, cero medios gestionados locales, reapertura fría y mismo MP4 sin nuevo render; artefactos/ajustes/captions idénticos.
- Bundle inmutable y backups/rollback R2 compatibles retenidos; fuente y pruebas de esta rama permiten reproducir la combinación. No modificar el proyecto utilizado como referencia.
- **Límites:** Push, no certificación de sincronización Stage nueva; cámaras planas, no 360; no garantiza calidad semántica de Whisper. Suite focal, no nueva batería E2E general.
- **Conservar porque:** acredita el recorrido privado real de usuario, incluyendo descarga y persistencia fría R2, posterior a los fixtures CI de G01.

## G14 — LAB-JM Stage + Push funcional (bloque E, 03/12/2026)

- **Fuente fijada:** Montara `19b7c9855a2af81900f6900b12ce1a375c556d6f`, rama de trabajo `feat/jm-r2-private-media-20261130`; referencia conservada `reference/jm-stage-push-2026-12-03`. Engine API/editor `83e7088d40631db5cfb15c4933ad85800f7a330d`, Mixer `f15ff91c1b80fc5f157099dcd9451d958d553ae6`; gitlinks y manifiesto efectivo coinciden. Companion Mac `0.6.16`, perfil de origen JM con renderer `5e8e4f3c4061684b605db5621edc8147ae877d16`. Sin PR nueva, merge ni despliegue fuera de JM.
- **Evidencia:** propietario acepta funcionalmente A–D; [render/descarga Stage](https://github.com/Montara-Projects/Montara/issues/216#issuecomment-7363385129), [reapertura humana](https://github.com/Montara-Projects/Montara/issues/216#issuecomment-7363426646), reproducción/edición real C y G13 para Push. En E, 17 peticiones por la API pública autenticada, todas HTTP200; apertura de ambos proyectos, editores y resultados existentes; seis metadatos Stage y 60 Push byte-idénticos. Sin nuevo render/importación/sincronización. 3.076 entradas del bundle verificadas.
- **Stage:** 15 tomas, dos originales verificados, 360/keyframes y encuadres guardados; MP4 nativo 84,267007 s, H.264 1920×1080/AAC estéreo44,1kHz, 192.927.608 bytes, SHA `cba470d9c9977cc8a0d57d743858535e2aca3293b77af1aeaa98f21f7dc4b6d0`. Salida nativa, descarga Brave y recuperación HTTP de Companion coinciden. ffprobe y decodificación completa de vídeo/audio PASS.
- **Push:** seis cámaras/21 tomas/35 s; 55 cues guardados recuperados completos (el recuento histórico18 no es un contrato del documento actual). MP4 existente y descarga pública recuperada con SHA `ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239`, 14.760.795 bytes, coincidente con catálogo R2 y copia Mac. Se reutiliza la recuperación fría sin render certificada en G13.
- **Corrección conservada:** 19b7c98 elimina el falso mismatch AST entre Python3.11/3.12 sin modificar el proof protegido ni el renderer. Conserva los arreglos del reproductor/editor y R2. No equivale a una nueva batería E2E general de Linux ni a nuevos ensayos humanos de navegador durante E.
- **Límite explícito:** el MP4 definitivo Stage se conserva/recupera en Mac/Companion; ese hash no figura en el catálogo R2 del workspace. **No es un PASS de archivado R2 de Stage nativo**, ni de recuperación en otro equipo/perfil. C4 Save shot/Swap, notarización, Windows y calidad de Whisper quedan fuera de esta certificación.
- **Recuperación y motivo de conservación:** [procedimiento y resultados](docs/lab/JM_STAGE_PUSH_GOLDEN_20261203.md); conservar bundles/proofs/backups compatibles R2 y los outputs locales. Es la combinación funcional real de JM aceptada por el propietario, con fuentes/pines efectivos y archivos finales comprobados; no restaurar un baseline pre-R2 ni sobrescribir proyectos posteriores.

## G15 — LAB-JM R2 Owner y Save Shot por HTTPS (08/12/2026)
- Repositorio Montara-Projects/Montara,rama fix/jm-release-candidate-20261208,commit runtime c808937e070449ca637ebc6d77745ee2fcf5bc3f;API83e7088/renderer5e8e4f3/Mixerf15ff91. Sin PR ni merge aMAIN.
- PASS público:2Owners nuevos concurrentes,vídeo+audio,R2coldSHA,aislamiento403/CSRF403,DynamicUser/PrivateNetwork,cierre202→200 yevicción verificada. Rollbackdea5878 probado con medios sóloR2.
- Brave frío:5Save/5Swap,10aislamientos;imagenSave3,620s frente6,337s,Swap2,557s.15tomas/tiempos preservados,0workers QA al terminar.
- Evidencia:docs/lab/JM_RELEASE_CERTIFICATION_20261208.md y evidence/20261208. Conserva referencia operativa del namespace y cierre seguro;no sustituyeG14 ni acredita un nuevo Stage/Push E2E humano completo. PrecisiónCFR30 en candidato separado,no incluida.

## G16 — LAB-JM Stage CFR30: preview pública y receta nativa (08/12/2026, alcance acotado)
- Montara 3f8708c3548a6a5869c3fefcc7053eac63093e3f, API9a25f8c31f81264eda574e5bb6b11dda73c78445, renderer2b02cab44cd2619eaaac423b13dd6a1aee6b5809, Mixerf15ff91, Companion0.6.16. Referencia local reference/jm-stage-cfr30-https-2026-12-08; no push/merge.
- HTTPS Owner sintético autorizado: 3 ventanas full-shot exactas 62–68,95,62, audio correcto; receta HTTPS real consumida por wrapper nativo con originales SHA verificados. MP4 129frames/4,30s audio+video, interiores60:69 coinciden con preview, decode íntegro, SHA f8278d793ae61f01be0b25fb9035d823234ba0bd37a0d3ac6a0574f49224dbd1. Cierre3,47s/revocación PASS.
- Alcance plano CFR30 PTS0 velocidad1, fixture; no browser-click→Companion E2E nuevo ni aceptación humana, 360/VFR/retime general ni Stage MP4 en R2. G14/G15 conservados. Retime plano cd7bc76 candidato independiente no desplegado; 5 fallos360 heredados reproducidos; NO Golden V1 general.
- Evidencia: docs/lab/JM_D_PRECISION_CERTIFICATION_20261208.md y evidence/20261208.
