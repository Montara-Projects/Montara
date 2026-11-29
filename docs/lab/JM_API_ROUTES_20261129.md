# LAB-JM — auditoría transversal API, 29/11/2026

## Alcance y conclusión

Auditoría acotada a 20 minutos. Se examinaron las llamadas de todos los módulos web, el puente, los cuatro clasificadores privados, Workspace Gate, admisión broker/socket, handlers Engine y contratos locales Companion. **No certifica todos los recorridos de interfaz ni termina las familias pendientes.** Sin renders, Whisper, cambios Engine/Mixer, Companions ni MAIN.

## Correcciones

- Siete GET JSON antes bloqueados: `/montara/show/editor`, `/api/v1/show/narrator`, `/api/v1/show/podcast/plan`, `/api/v1/show/story/plan`, `/api/v1/show/decisions`, y estados `/api/v1/show/{podcast,story}/program-preview`. Sin query ni método mutante. No se habilita comenzar esos renders.
- GET `/api/v1/edit/timeline?kind=show|podcast|story`; music se conserva. Enum cerrado, un solo parámetro. PATCH sigue limitado a music por el gateway; no se presenta como edición Show completa.
- Audio y descarga `/montara/mix/<12hex>/result`, audio track/fx: antes el elemento nativo no adjuntaba CSRF aunque la ruta estuviera autorizada. Ahora usa el transporte autenticado y acotado existente. Sin cambios de rutas/propietario/MIME/límites en el servidor.
- El puente rechaza métodos no autorizados de las rutas estáticas y claves query duplicadas, igual que el gateway. No se añaden comodines.

## Correspondencia y límites de cobertura

- 308 puntos de llamada/sink AST: 225 dirigidos al servidor, 22 llamadas locales Companion y 61 URLs dinámicas.
- 151 combinaciones únicas método/patrón del servidor: 68 ejemplos admitidos, 78 rechazados, 2 metadatos del puente y 3 expresiones auxiliares no resueltas. Son **patrones/ejemplos**, no 151 endpoints certificados; una query construida dinámicamente puede necesitar otro ejemplo.
- Las 61 expresiones dinámicas, medios recibidos en respuestas y ramas de UI requieren revisión de productor/consumidor; no cuentan como funcionamiento probado.
- `tests/api-route-audit/reviewed.json`: inventario de cada llamada, línea, método, patrón, URL representativa, decisión real puente/gateway y motivo pendiente.
- Prueba de inventario falla con nuevas llamadas/patrones o cambios de política; matriz separada comprueba GET/POST/PUT/PATCH/DELETE/HEAD y parámetros adversarios. Workflow pequeño de PR, sin render.
- El broker no tiene una segunda lista por endpoint: verifica sesión/Owner/workspace/generación y FD. La autorización de rutas reside en el gateway y la validación de archivos en el worker. No modificar ledgers ni brokers.

## Pendientes por prioridad

| Prioridad | Familia | Bloqueo concreto / siguiente paso |
|---|---|---|
| Alta | Show storyboard `/api/v1/show/scenes` | Su GET adopta estado y puede guardar propuestas; revisar efectos y medios privados antes de admitirlo. Las consultas nuevas no equivalen a Show operativo. |
| Alta | Mastering `/montara/master` y jobs/result | El resolver admite rutas locales amplias sin modo remoto; necesita guardia de medios del Owner en el worker y transporte autenticado de audio/descarga. No abrir solo la ruta. |
| Alta | Mixer POST `/montara/mix/<id>/reference` | Falta contrato multipart acotado y comprobación de fuente en worker; no habilitado. Revisar también URLs externas de reference/link ya existentes con sus defensas downstream. |
| Alta | Show mutaciones, overlays/clips/captions/review/plan | Validar esquemas, revisión y proyecto actual; PATCH requiere alias específico compatible con la entrada privada, nunca proxy genérico. |
| Alta | Show source/library/podcast view/playback | Verificar registro del medio, dueño, MIME/range/límites y src/blob autenticado; rutas path/asset no se habilitan por tamaño o apariencia. |
| Media | Push packs / reels | Familia distinta del wizard Push: autorización por pack, proyecto y medios; conservar actual Push/Captions/Whisper. |
| Media | Music biblioteca/import/link/place/credits | Propiedad del recurso, fuentes externas/SSRF y scope de project_id; no asumir que el contrato del Mixer cubre esta biblioteca. |
| Media | 61 productores de URLs dinámicas y Companion | Trazar URL devuelta y puerto/contrato real por entorno; no reconfigurar Companions instalados. |

## Referencias reutilizadas

Catálogo existente G01/G04: Stage/Push/Captions y contratos timeline reales. G07/G08: Music/Mixer/recuperación. Se compararon handlers actuales fijados, no se restauró un checkout antiguo ni se repitió la auditoría histórica.

## Matriz completa de patrones del servidor

`admitido` significa que el ejemplo pasa el clasificador, **no** una aceptación funcional de ese módulo. `pendiente` puede incluir parámetros dinámicos aún no representados.

| Método | Patrón frontend | Resultado del ejemplo |
|---|---|---|
| DELETE | `/montara/master/{}` | pendiente |
| DELETE | `/montara/uploads/{}` | admitido |
| GET | `/api/v1/artifacts/sync` | admitido |
| GET | `/api/v1/captions/auto-read/status` | admitido |
| GET | `/api/v1/edit/native-master?{}` | pendiente |
| GET | `/api/v1/edit/native-recipe?project_id={}` | pendiente |
| GET | `/api/v1/edit/native-source/{}?{}` | pendiente |
| GET | `/api/v1/edit/shot?index={}` | admitido |
| GET | `/api/v1/edit/timeline?kind=music` | admitido |
| GET | `/api/v1/edit/timeline?kind={}` | admitido |
| GET | `/api/v1/project` | admitido |
| GET | `/api/v1/show/characters` | pendiente |
| GET | `/api/v1/show/characters/edit?asset={}` | pendiente |
| GET | `/api/v1/show/clips/{}/media` | pendiente |
| GET | `/api/v1/show/decisions` | admitido |
| GET | `/api/v1/show/library` | pendiente |
| GET | `/api/v1/show/library/file?path={}` | pendiente |
| GET | `/api/v1/show/narrator` | admitido |
| GET | `/api/v1/show/podcast` | pendiente |
| GET | `/api/v1/show/podcast/plan` | admitido |
| GET | `/api/v1/show/podcast/view?{}` | pendiente |
| GET | `/api/v1/show/scenes` | pendiente |
| GET | `/api/v1/show/source?path={}` | pendiente |
| GET | `/api/v1/show/story` | pendiente |
| GET | `/api/v1/show/story/plan` | admitido |
| GET | `/api/v1/show/video-library` | pendiente |
| GET | `/api/v1/show/video-library/{}/media` | pendiente |
| GET | `/api/v1/show/{}/program-preview` | pendiente |
| GET | `/api/v1/wizard/compose-base?t={}` | admitido |
| GET | `/api/v1/wizard/review/preview/{}?v={}` | admitido |
| GET | `/api/v1/wizard/review?render={}{}` | admitido |
| GET | `/api/v1/wizard/spherical-preview?{}` | pendiente |
| GET | `/api/v1/wizard/spherical-source-frame?source={}` | pendiente |
| GET | `/api/v1/wizard/status` | admitido |
| GET | `/api/v1/wizard/status{}` | admitido |
| GET | `/api/v1{}` | pendiente |
| GET | `/montara/branding` | admitido |
| GET | `/montara/companion/version` | admitido |
| GET | `/montara/greenscreens` | pendiente |
| GET | `/montara/logo` | admitido |
| GET | `/montara/logo?t={}` | admitido |
| GET | `/montara/master/{}` | pendiente |
| GET | `/montara/mix/{}` | admitido |
| GET | `/montara/mix/{}/fx/{}/{}` | pendiente |
| GET | `/montara/mix/{}/reference/link` | admitido |
| GET | `/montara/music` | pendiente |
| GET | `/montara/music/credits?format=json&project_id={}` | pendiente |
| GET | `/montara/music/link` | pendiente |
| GET | `/montara/music/more` | pendiente |
| GET | `/montara/push/packs{}` | pendiente |
| GET | `/montara/recovery/latest` | admitido |
| GET | `/montara/samples?platform={}&variant={}` | metadato puente |
| GET | `/montara/session/{}` | admitido |
| GET | `/montara/session/{}/listen?{}` | pendiente |
| GET | `/montara/session/{}/local-plan?{}` | pendiente |
| GET | `/montara/session/{}/mix-preview?song={}` | pendiente |
| GET | `/montara/session/{}/result/{}` | pendiente |
| GET | `/montara/session/{}/result/{}?v={}` | pendiente |
| GET | `/montara/session/{}/video-source` | admitido |
| GET | `/montara/session/{}/waveform` | admitido |
| GET | `/montara/show/editor` | admitido |
| GET | `/montara/show/editor/audio/{}` | pendiente |
| GET | `/montara/show/examples` | pendiente |
| GET | `/montara/show/sample` | pendiente |
| GET | `/montara/show/sample?variant={}` | pendiente |
| GET | `/montara/show/shelf{}` | pendiente |
| GET | `/montara/uploads` | admitido |
| GET | `/montara/version` | metadato puente |
| HEAD | `/api/v1/edit/native-source/{}?{}` | pendiente |
| PATCH | `/api/v1/edit/shot` | admitido |
| PATCH | `/api/v1/edit/timeline` | admitido |
| PATCH | `/api/v1/show/audio/tracks/{}` | pendiente |
| PATCH | `/api/v1/show/captions/{}` | pendiente |
| PATCH | `/api/v1/show/podcast/plan/{}` | pendiente |
| PATCH | `/api/v1/show/review/{}` | pendiente |
| PATCH | `/api/v1/show/story/plan/{}` | pendiente |
| PATCH | `/api/v1{}` | pendiente |
| POST | `/api/v1/captions/auto-read` | admitido |
| POST | `/api/v1/settings/camera-roles` | admitido |
| POST | `/api/v1/settings/camera-subjects` | admitido |
| POST | `/api/v1/settings/camera-types` | admitido |
| POST | `/api/v1/settings/fillers` | admitido |
| POST | `/api/v1/settings/spherical-landmarks` | admitido |
| POST | `/api/v1/settings/stage-performers` | admitido |
| POST | `/api/v1/settings/video-light` | admitido |
| POST | `/api/v1/show/captions/enabled` | pendiente |
| POST | `/api/v1/show/captions/style` | pendiente |
| POST | `/api/v1/show/characters` | pendiente |
| POST | `/api/v1/show/characters/prepare-layer` | pendiente |
| POST | `/api/v1/show/clips/{}/save-edit` | pendiente |
| POST | `/api/v1/show/clips/{}/settings` | pendiente |
| POST | `/api/v1/show/library/pictures/cutout` | pendiente |
| POST | `/api/v1/show/library/pictures/edited-copy` | pendiente |
| POST | `/api/v1/show/library/visibility` | pendiente |
| POST | `/api/v1/show/narrator/framing` | pendiente |
| POST | `/api/v1/show/references/video` | pendiente |
| POST | `/api/v1/show/references/video/{}/download` | pendiente |
| POST | `/api/v1/show/review/add` | pendiente |
| POST | `/api/v1/show/review/render` | pendiente |
| POST | `/api/v1/show/scenes/{}/decision` | pendiente |
| POST | `/api/v1/show/scenes/{}/overlays` | pendiente |
| POST | `/api/v1/show/scenes/{}/preview` | pendiente |
| POST | `/api/v1/show/scenes/{}/stickers/{}/preview` | pendiente |
| POST | `/api/v1/show/video-library/{}/place` | pendiente |
| POST | `/api/v1/show/{}/program-preview` | pendiente |
| POST | `/api/v1/wizard/cancel` | admitido |
| POST | `/api/v1/wizard/compose` | admitido |
| POST | `/api/v1/wizard/draft` | admitido |
| POST | `/api/v1/wizard/prepare` | admitido |
| POST | `/api/v1/wizard/projects/new` | admitido |
| POST | `/api/v1/wizard/projects/open` | admitido |
| POST | `/api/v1/wizard/review/render` | admitido |
| POST | `/api/v1/wizard/review/replace` | admitido |
| POST | `/api/v1/wizard/start` | admitido |
| POST | `/api/v1/wizard/upload` | admitido |
| POST | `/montara/activity` | pendiente |
| POST | `/montara/branding` | admitido |
| POST | `/montara/greenscreens/{}/use` | pendiente |
| POST | `/montara/logo` | admitido |
| POST | `/montara/master` | pendiente |
| POST | `/montara/mix` | admitido |
| POST | `/montara/mix/projects` | admitido |
| POST | `/montara/mix/{}/reference` | pendiente |
| POST | `/montara/mix/{}/reference/link` | admitido |
| POST | `/montara/mix/{}/render` | admitido |
| POST | `/montara/music/import` | pendiente |
| POST | `/montara/music/link` | pendiente |
| POST | `/montara/music/more` | pendiente |
| POST | `/montara/music/place/{}` | pendiente |
| POST | `/montara/session` | admitido |
| POST | `/montara/session/{}/cancel` | admitido |
| POST | `/montara/session/{}/include` | admitido |
| POST | `/montara/session/{}/local-result` | admitido |
| POST | `/montara/session/{}/mix-preview` | admitido |
| POST | `/montara/session/{}/prepare` | admitido |
| POST | `/montara/session/{}/render` | admitido |
| POST | `/montara/session/{}/save-mix` | admitido |
| POST | `/montara/session/{}/songs` | admitido |
| POST | `/montara/session/{}/suggest` | admitido |
| POST | `/montara/session/{}/video-master` | admitido |
| POST | `/montara/show/cuts` | pendiente |
| POST | `/montara/show/direction` | pendiente |
| POST | `/montara/show/examples/{}/prepare` | pendiente |
| POST | `/montara/show/playback/{}` | pendiente |
| POST | `/montara/show/shelf` | pendiente |
| POST | `/montara/show/shelf/{}/use` | pendiente |
| POST | `/montara/show/shelf/{}/visibility` | pendiente |
| POST | `/montara/uploads` | admitido |
| POST | `/montara/uploads/{}/finish` | admitido |
| PUT | `/api/v1{}` | pendiente |
| PUT | `/montara/uploads/{}` | admitido |

## Resultados y despliegue

- Código desplegado **c5e1e58ad8ecec0f6ac3c06502562591ec574049**, portal/editor LAB-JM únicamente.
- Linux: **50 PASS + 503 subtests PASS**, 14.34 s. Node bridge PASS. Fuente instalada: 8/8 handlers GET presentes.
- Mac: **33 PASS + 473 subtests PASS**, con TMPDIR=/private/tmp; Node bridge PASS. El primer intento tuvo seis fallos por alias de directorio temporal /var frente a /private/var; no se modificaron las guardias para ocultarlos.
- La primera preparación Linux omitió web/ en el fixture: falló el inventario con ENOENT. Se corrigió el fixture para usar los archivos web reales del bundle y se repitió toda la selección; PASS. No fue un fallo del servicio.
- Portal: health 200; nuevas rutas privadas sin sesión 401. Servicios/PIDs protegidos sin cambios y 44 JSON del proyecto activo idénticos.
- Worker/broker no reiniciados; worker Montara 8ee1413, Engine 2afcb03, Mixer f15ff91. Sin cambios de datos, Companion ni otros entornos.
- Espacio final observado: **2.14 GiB**. No hubo gastos ni ampliaciones.
- Rollback: copia protegida de las dos configuraciones anteriores (drop-in portal y release.env). Tras comprobar inactividad, restaurarlas, daemon-reload y reiniciar únicamente portal JM; bundle anterior ae504a1 conservado e inmutable.
- No se han ejecutado renders, recorrido visual completo, Google Login humano nuevo ni GitHub Actions. La prueba de nuevas lecturas usa handlers fixture para aislamiento; su existencia en el worker se comprueba por separado. No confundir con Show E2E.
- Siguiente punto exacto: cerrar el contrato de `/api/v1/show/scenes` (adopción/guardado), luego source/media y escrituras Show; proteger resolver Mastering en worker antes de autorizar su POST. Mantener pendientes bloqueados hasta pruebas propias.

### Postflight HTTPS público

- `/healthz` devuelve 200 en el dominio público JM.
- GET privado `/montara/show/editor` y `/api/v1/show/podcast/plan` sin sesión: 401 por HTTPS, conservando autenticación.
- WorkingDirectory/manifiesto efectivos confirman c5e1e58; hashes de bridge y clasificador desplegados idénticos a los probados.
- SHA-256 bridge: `af6942da2dc558d16f091eb2ae6fbd477e4da119aac48a9c64b7bb500175362a`.
- SHA-256 clasificador Stage: `b921b265902d37b62f574e5852d0c2ecadc52f93cec60bebdce7639d6014c046`.
