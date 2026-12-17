# Editor y dirección de cámaras — 17/12/2026

JM `041a6ce21d1c3585519de41c68aad2723626c573`, Engine `e23ad5bb476bfd22ac8da29edf774eee53e0f0ed`. No integrado en main. Estado de activación y aceptación al final del informe.

## Cambios

- Preparación: heartbeat incluso al reutilizar sincronización; un trabajo cancelado termina el indicador y muestra recuperación, sin sondeo infinito de imágenes.
- Frames: publica las tarjetas guardadas sin esperar vídeos ni lotes de tres imágenes; carga imágenes próximas a la pantalla.
- Edit: abre el diálogo con imagen guardada e indicador inmediatamente; precarga limitada de metadatos y clips; Cancel libera una apertura pendiente. La vista guardada usa su clip existente; un borrador nuevo sigue usando el renderer real.
- Se conserva la posición de reproducción/selección entre revisiones y el desplazamiento de cortes. Al recargar se mantiene el recorrido de navegación; la carga transitoria no añade una segunda entrada de Frames.
- Caché acotada de documentos con identidad de archivo e invalidación por reemplazo atómico; copia sólo el segmento editado. Escritura compacta con los mismos valores JSON. La revisión canónica y el control de concurrencia se mantienen.
- Gateway: consultas de control leen metadatos persistentes sin recorrer vídeos; sólo el status de un worker frío recupera y abre el proyecto verificado por el broker. Save/borrador usan la recuperación acotada existente del plano. Se mantienen sesión, CSRF, generación, raíz de propietario, elección y revisión; una ruta ajena se rechaza antes de recuperar medios.
- Los nuevos planes no duplican cientos de ventanas de calidad en cada segmento. Las mediciones originales siguen en la caché por fuente.
- Dirección: diferencia fuentes por identidad real, aprende encuadres de ejemplos humanos, pondera exposición, contraste, actividad visible y expresión disponible; penaliza ciclos cortos y encuadres similares recientes. Alterna generales, personas y detalles de actividad sin inventar nombres de instrumentos.
- Las frases/energía musicales intervienen en selección y movimiento; los solos sólo se asocian a un instrumento si existe evidencia anotada fiable. No se ha añadido un reconocedor universal de instrumentos.
- Cámaras fijas: paneos horizontales/verticales, aproximación, apertura y pausas con movimientos nativos existentes. Cámaras móviles: conserva el movimiento del operador.
- La aplicación de un tramo automático usa la API privada con revisión exacta y límite humano; no puede modificar vistas guardadas ni planos anteriores. Los campos de mantenimiento no se admiten en el gateway público.

## Compatibilidad y preservación

La comprobación de compatibilidad detectó mejoras desplegadas que faltaban en Git. Se recuperaron exactamente sus fuentes de estabilización, prioridad de edición y borradores; la receta nativa y los archivos core permanecen idénticos al renderer aprobado `f79750d9836ab11874047361b720901620ff2dc2`. No se requiere actualizar Companion.

Copias privadas completas antes del cambio. El candidato conserva exactamente los primeros 71 de 106 planos y todos los tiempos. Los 35 restantes se prepararon sobre una copia del proyecto; se revisó una hoja de 12 encuadres y dos previsualizaciones de paneo. Hay 11 generales, 3 detalles de actividad y otros encuadres de personas, con distintas familias de movimiento. No equivale a aceptación artística humana.

## Comprobaciones

- Linux: 229 Engine y 20 Montara /24 subpruebas PASS.
- Gateway/Owner sobre Linux con sockets y credenciales de prueba reales: 39 PASS /34 subpruebas. Incluye dos propietarios, CSRF/generación, rechazo de ruta ajena antes de recuperación, recuperación fría única y controles calientes sin R2.
- JavaScript dirigido: 43 PASS. Brave de desarrollo: 2 pruebas reales de diálogo PASS, incluida cancelación durante una consulta bloqueada.
- Prueba de borrador: no modifica proyecto, plan, historial ni revisión guardada.
- Misma VM, copia del mismo proyecto de 106 planos: metadatos calientes 1,03–1,09 s → 0,009–0,011 s; imagen preparada 2,08 s → 0,062 s; guardar un plano 5,11 s → 1,17 s. JPEG idéntico por SHA-256. Son tiempos del backend, sin red ni tiempo humano; la primera imagen nueva aún tarda varios segundos.
- E2E Stage Linux sintético PASS: `python tests/e2e_journey.py --output /tmp/montara-jm-direction-e2e-gateway-final --mode stage --synthetic`. Subida, sync, montaje, Edit/Cancel/reabrir/Save, navegación tras recargar, render, descarga, decodificación completa, restauración y añadir otro archivo. MP4 20,00 s, 1920×1080, audio presente, ambas cámaras, ninguna exclusión. Capturas finales de Frames, Edit, Result y restauración revisadas; el navegador headless no reproduce H.264, por lo que los fotogramas y la decodificación se comprueban además con FFmpeg. Recorrido 113,528 s; export 69,918 s. No es un benchmark de rendimiento con metraje real.
- Se corrigieron el manejador de avisos y el selector de subida de la prueba, además de la pérdida real de navegación encontrada durante su ejecución.

## Activación y límites

Activado sólo LAB-JM. Portal y broker en 041a6ce; Engine e23ad5bb. Worker idle cerrado y confirmado por el broker, snapshot consistente de ledger/configuración y hashes de todos los proyectos/planes/sync idénticos durante cada activación. La aplicación posterior de los 35 planos usa revisión exacta y comprobación de identidad; los primeros 71 objetos y todos los tiempos permanecen idénticos. project.json y sync_map no cambian. El plan pasa de 31,8 MB a 11,2 MB mediante JSON compacto y eliminación de análisis redundante sólo en los planos nuevos.

El último control de Brave real quedó bloqueado por la herramienta de pantalla (tamaño 0×0). Antes de ese fallo se observó recuperación fría y fue necesario abrir explícitamente Frames; no se certifica todavía Play/edit HTTPS con el último gateway. MAIN, FER y Companion no se modifican. El disco de originales está ausente: no se ha generado un MP4 nuevo con originales. Mantener copias de proyecto y configuración; no restaurar un ledger antiguo sobre trabajos nuevos.

Configuración de rollback privada final: `montara-jmlab-direction-20261217T184428Z`; copia previa del montaje: `montara-jmlab-tail-apply-20261217T182841Z`. Volver al código anterior no restaura automáticamente el montaje. No sustituir el proyecto ni el ledger en uso; conservar cambios humanos posteriores. La recuperación del montaje debe revisarse por plano si llegara a solicitarse.

## Reproducción dirigida

- Engine: `python -m pytest tests/test_automatic_director.py tests/test_editor_document_cache.py tests/test_edit_timeline.py tests/test_single_shot_editor_isolation.py tests/test_stage_shot_continuity_isolation.py tests/test_visual_motion_sync.py tests/test_automatic_sync_job.py tests/test_camera_timing_resolution.py tests/test_wizard_prepare_admission.py tests/test_wizard_progress.py tests/test_visual_sync.py tests/test_sync.py tests/test_fixed_camera_moves.py tests/test_fixed_camera_composition_safety.py tests/test_flat_framing.py tests/test_stage_performers.py -q` (Linux, 229 PASS).
- Owner: `python -m pytest tests/test_native_owner_h3_authenticated_gateway.py tests/test_native_owner_workspace_gate.py tests/test_native_owner_camera_sync.py -q` (Linux, 39 PASS /34 subpruebas; usa SO_PEERCRED, no es una prueba portable de macOS).
- Navegador: `python -m pytest tests/test_stage_inline_editor_browser.py -q` (Brave de desarrollo, 2 PASS).
- JS: `node --test tests/test_shot_preparation_liveness.cjs tests/saved-edit-resume.test.cjs tests/stage-photo-first.test.cjs tests/music-shot-buttons.test.cjs tests/stage-shot-isolation.test.cjs tests/stage-continuous-review.test.cjs tests/stage-preview-isolation.test.cjs tests/stage-saved-pov-keyframes.test.cjs tests/loading-music-transport.test.cjs` (43 PASS).

Ancestralidad: `6cafc988..e23ad5bb` Engine y `9aad1c8..041a6ce` JM conservan el ancestro. Mixer no cambia. La comparación A/B es backend, no prueba un objetivo de un segundo en HTTPS. El algoritmo combina heurísticas verificables; no equivale a comprender todos los instrumentos ni a una aprobación artística de cada plano.
