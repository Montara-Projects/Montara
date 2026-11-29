# JM — estabilidad Stage/Push contra G01 — 29/11/2026

## Resultado y alcance

**Recorridos API reales PASS; E2E visual en navegador BLOCKED.** Desplegado solo JM: Montara `296bde100ee145c5b75ee4e465fb2a431e247ef1`, Engine `e8d50a4da26300ad306cbff145ed861e9a2f62bb`, Mixer f15ff91 conservado. Fuente de partida c510aa5/f4054e9; ancestralidad de Engine comprobada. No cambios MAIN/FER/Companion ni nuevas herramientas o infraestructura.

G01 (67f7f35 / Engine 9af275b) se utiliza como contrato: subir → proyecto → preparación/sincronización → Frames/edición → guardar/abrir → render → captions Push → Result/descarga → reapertura y descarga idéntica. No downgrade. Prueba acotada con dos cámaras sintéticas 640×360/24fps de 20 s que comparten un WAV; exportación real Stage 1080p/20 s y Push vertical/15 s. No se afirma equivalencia con una actuación larga o Companion nativo.

## Bloqueos encontrados y corregidos

1. **Arranque del worker:** bundle c510aa5 conservaba enlace al Engine 2afcb03 aunque el broker fijaba f4054e9; el preflight real devolvía Untrusted JM/Engine bundle relationship. El lanzador también anunciaba 2afcb03. Nuevo bundle enlaza al Engine aprobado, el lanzador anuncia su pin y conserva íntegros los overlays revisados del runtime. La comparación samefile existente se recupera en fuente. Broker/launcher dedicados JM coherentes con su allowlist de scripts, sin ampliar permisos ni tocar otro broker.
2. **Push después de captions:** render, composición y descarga inicial funcionaban; al reabrir quedaba WizardJob.result apuntando al MP4 limpio retirado después de componer. GET result devolvía 404. Abrir un proyecto ahora descarta el trabajo terminado y recupera el manifiesto final persistido; rechaza actividad real con 409.
3. **Render de Frames recuperado:** al desaparecer el trabajo en memoria, render_review exigía waiting_review y devolvía 409. Reutiliza ahora el edit_plan guardado y el bloqueo de proyecto existente. No prepara, sincroniza ni reedita las fuentes. No adopta un plan vacío ni interrumpe otro trabajo.

## Pruebas ejecutadas

- `TMPDIR=/private/tmp python3 -m unittest discover -s tests -p test_native_owner_systemd_entry.py -q`: **9 PASS**. TMPDIR canónico evita dos discrepancias /var frente a /private/var de fixtures Mac; sin quitar comprobaciones.
- Engine Linux empaquetado, `pytest -p no:cacheprovider -q tests/test_reopen_composed_result.py`: **2 PASS**, 2.22 s. Resultado final tras trabajo obsoleto, rechazo de trabajo activo y adopción fría del plan. Solo el arranque del thread está sustituido en esa unidad; el recorrido siguiente usa FFmpeg real.
- Correspondencia API **3 PASS**; controlador de recuperación Node **3 PASS**.
- `tests/e2e_jm_stage_push_contract.py`: gateway Owner, sesiones SQLite sintéticas y CSRF reales, admisión/Unix socket verificados y Montara/Engine reales. Sin mocks de sincronización, edición, render, composición o descarga. No Google real, navegador, puerto público ni Companion en ese recorrido.
- Stage **PASS**: subida de dos cámaras y WAV, sync real, Save shot de encuadre/movimiento, persistencia del plan al abrir, render, descarga, ffprobe, decodificación completa y nueva descarga idéntica tras reapertura. **122.53 s**.
- Push **PASS**: mismo recorrido con 15 s vertical, captions manuales con estilo/tiempos, composición, descarga y reapertura del resultado final. **52.09 s**.
- MP4 copiados al Mac; SHA-256 idénticos al informe de la VM. ffprobe y decodificación completa repetidos en el Mac. Fotogramas exportados examinados: Stage horizontal y captions visibles en Push. Son fotogramas del resultado, no capturas de la UI.

| Archivo | Duración | Vídeo | Audio | Bytes | SHA-256 |
|---|---:|---|---|---:|---|
| stage.mp4 | 20 s | H.264 1920×1080 | AAC | 42030552 | 86d06c5ef27d1df16d3954030d380376120c8b3ad9ddbada8f78c2b56b0a91f1 |
| push.mp4 | 15 s | H.264 1080×1920 | AAC | 2647191 | c8b2c3e7845485871dea50f1bceb2989766af740a97ae0d7a3551cba4eaf3465 |

## Espacio, despliegue y límites

Preflight inicial: 1.33 GiB libres, cero workers JM, portal/broker activos. Test limitado a 500 MiB de crecimiento y reserva de 768 MiB, verificada durante los trabajos. Sin borrar proyectos, modelos o rollback. Nuevos bundles reutilizan inodos de código inmutable: cada archivo modificado se desenlaza antes de escribir; hashes/enlace del release anterior permanecen idénticos.

La VM se encontró apagada al retomar la intervención; se arrancó la instancia existente con la misma IP. El log del primer test ya registraba el fallo Push antes del apagado: no se atribuye ese 404 al apagado. No se desactivó montara-idle ni se cambió infraestructura.

Publicación condicionada a ambos informes PASS y SHA de los archivos. Cero workers/leases activos, backup privado portal+broker+env y preflight real de la relación de bundles. Postflight: portal y broker activos, WorkingDirectory de portal/broker corresponden al candidato, salud HTTPS 200; otros servicios conservan estado/PID respecto al preflight tras el arranque. Libre final **1.24 GiB**. No se declara un nuevo worker Google aceptado: se comprobó el preflight exacto y la configuración efectiva; se asignará al entrar el propietario.

**BLOCKED visual:** Playwright está instalado, pero falta chromium_headless_shell-1194 en la VM. Se intentó launch y devolvió Executable does not exist. No se descargaron herramientas nuevas con ese disco. Pendiente: recorrer Footage→Result en navegador autenticado contra JM servido, y validar Companion si se desea su recorrido nativo. No presentar el API PASS como E2E visual/publicación general aceptada.

Rollback: cerrar por Owner cualquier worker nuevo si lo hubiera y confirmar inactividad; restaurar portal.conf, broker.conf y release.env desde backup privado de esta activación; daemon-reload y reiniciar solo portal/broker JM. Bundles anteriores y artefactos se conservan. No revertir proyectos ni borrar metadatos.
