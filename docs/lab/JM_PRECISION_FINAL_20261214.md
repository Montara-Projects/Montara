# JM — precisión y exportación, 14/12/2026

Estado: **validación acotada y despliegue JM; certificación general V1 pendiente**. No promoción a MAIN. [Evidencia estructurada](evidence/20261214/jm-precision-gates.json). Se conservan los resultados Mixer/Full Session de [13/12](JM_MIXER_FINAL_20261213.md), las Golden References y las certificaciones CFR30/retime anteriores, sin repetirlas.

## Referencia estable y versiones efectivas

- Referencia inmutable Mixer/Full Session: `6f94ea8bfe36adf1ea2a6ec7eac3b8654160d9ee`, tag publicado `jm-mixer-full-session-stable-6f94ea8`. Bundle original de 3.091 entradas verificado; inventario SHA-256 `b3ccc16dc85c50cf27ebd805b52af2be37ea108d5e8d6023c40ccdf3188242d9`. Dependencias existentes preservadas, sin instalaciones. Copias e inventarios privados conservados en el directorio operativo de aceptación de esta fecha.
- Runtime público JM: **`eb6f2fbc206fcda30f50c2b3dee0f5e9dbe3fd70`**, API Engine **`eb9411f8fdf0ad3f501c964a9d2a7a70a1e46573`**, renderer **`2b02cab44cd2619eaaac423b13dd6a1aee6b5809`**, Mixer **`f15ff91c1b80fc5f157099dcd9451d958d553ae6`**, Companion **0.6.16**, adaptador JM **`ad9169f73dca3b1835ae1527d202ddf0a821824f17a8f11341e9e44c84b17201`**. Sin reinstalar ni modificar Companion.
- Bundle final: 3.091 entradas, inventario `b1810e3b84e8052d5cbddcc64ad310daaadb907e4570e18252182730e943cdab`; Engine emparejado mediante `samefile`. Portal, broker y worker efectivos comprobados, no sólo HEAD. Documentación posterior no implica otro despliegue.
- Montara: `71aa37f` mueve sólo el gitlink; `eb6f2fb` corrige sólo la declaración Engine del worker. Web/app/Mixer del runtime no cambian respecto de la referencia estable. Engine `c6fc57f46855736c7c956bc31f951eaa01bf01ba` añade velocidades al test; código desplegado sigue siendo `eb9411f`.

## Ancestralidad y compatibilidad

El 404 previo era una referencia no disponible remotamente, no evidencia de ausencia de integración. Recuperados los SHA completos y publicada la rama Engine de pruebas: `cd7bc764e90f14bb4e6f2c0fac86bdf7b7be9060` es ancestro de `ab348e8f77f397e03cea2006343bdacb3347601c`; GitHub compare confirma ahead=1/behind=0. `eb9411f` es hijo directo de `ab348e8`.

Comparación del proof del renderer: **126 archivos core protegidos idénticos**, receta nativa idéntica y firmas Python 3.11/3.12 conservadas. Sólo cambia `core/review_previews.py` como código audiovisual frente a API anterior; exportador nativo intacto. Durante la integración se reprodujo `/edit/native-recipe` HTTP500 por declaración antigua `ab348e8` en `native_owner_systemd_entry.py`, aunque el Engine montado era `eb9411f`. La prueba existente de pines reprodujo el fallo; `eb6f2fb` alinea esa declaración sin desactivar la comprobación. Receta HTTPS y render nativo real posteriores PASS.

## Gates ejecutados, sin extrapolación

| Gate | Resultado real |
|---|---|
| VFR, PTS inicial 1,25 s, intervalos 33/67 ms, inicios 0,6/1,1 s, velocidades 0,5/1/2 | **6 PASS Mac y 6 PASS Linux**, audio máster 1 s, SHA fuente intacto, 15 muestras preview exactamente iguales a exportación[::2] de 30 frames |
| Baseline anterior `ab348e8` | **FAIL reproducido**: primer caso compara identificador 23 con 20; candidato corrige el muestreo, sin relajar el oráculo |
| Compatibilidad/pin worker Montara | Mac **13 tests +21 subtests PASS**; Linux **11 +21 PASS**, 1 deselected por carecer de gitlink en el bundle; no contar como PASS esa exclusión |
| VFR por HTTPS, Owner sintético aislado | **3 previews HTTP200**, 15 frames cada una y secuencia exacta; receta HTTP200 declara API `eb9411f`/renderer `2b02cab`; no MP4 VFR completo desde Brave |
| Stage real Brave/Google/Companion instalado | **PASS acotado**: originales convencionales y equirectangular cosido locales, 3 tomas/6 s, velocidades 1/0,5/2, encuadre y movimiento; MP4 horizontal 1080p, 180 frames CFR30, H.264/AAC; descarga real Brave idéntica |
| Audio Stage | Desfase medido **0 s**; correlación con máster y envolvente de fundidos existente **0,9999765**, interior **0,9999970**; decodificación completa de ambos streams PASS |
| Push real Brave, captions | **PASS acotado**: fuente autorizada de 6 s subida entera explícitamente, reel 1080×1920/180 frames/H.264/AAC; 2 captions manuales incrustados, texto visto reproduciéndose en Brave; descarga y decode completos PASS |
| Push cierre/reapertura R2 | **PASS**: worker detenido/PID0/cgroup ausente, cero medios locales del proyecto; nuevo worker recupera Result y mismo MP4 sin render; project/plan/editor_state/export_manifest idénticos |
| Stage final nativo en R2 | **PENDIENTE, contrato ausente**: el producto conserva el MP4 en Companion, sin registrarlo como resultado Engine/R2 |
| Identidad general preview/export, keyframes arbitrarios y aceptación humana representativa | **PENDIENTE**, ver límites siguientes |

Comandos reproducibles de las regresiones nuevas:

```text
# Repositorio Engine separado, candidato c6fc57f:
python -m pytest -q -s tests/test_jm_vfr_offset.py
# Ejecutado en dos lotes para no repetir 1x: -k '1.0' y -k 'not 1.0'.
# Montara, Mac:
python -m pytest -q tests/test_native_owner_systemd_entry.py tests/test_renderer_compatibility.py
# Linux, sobre el bundle sin metadatos Git:
python -m pytest -q tests/test_native_owner_systemd_entry.py tests/test_renderer_compatibility.py -k 'not released_gitlink'
# MP4 descargados: probe streams/format y decodificación integral:
ffprobe -v error -show_streams -show_format -of json <resultado.mp4>
ffmpeg -v error -xerror -i <resultado.mp4> -map 0:v:0 -map 0:a:0 -f null -
```

Selección Linux distinta de Mac declarada, no suite global. Evidencias retime/360 anteriores reutilizadas de [JM_V1_RETIME_PUBLIC_20261208.md](JM_V1_RETIME_PUBLIC_20261208.md): 12 casos por plataforma y contratos estáticos/movimiento ya acreditados. No repetidos ni contados como pruebas nuevas.

## Medios y recorrido real: límites de la evidencia

Se usó un fragmento autorizado de TuneUp de 6 s, derivado de equirectangular cosido real; cámara plana derivada y WAV proceden del mismo audio. Importación efectiva en Brave mediante Companion y Google real. La sincronización automática de este fragmento devolvió `No camera audio matched`; **no es PASS de sincronización automática** y no se atribuye una causa no demostrada. Para aislar precisión, se empleó el mecanismo manual existente a offset0, sustentado por correlación PCM 0,9999999997, y un plan QA explícito de 3 tomas. No se tocó sincronización ni proyectos originales. No presentar el plan sembrado como edición manual completa del usuario.

Stage leyó 2 originales locales verificados, **0 bytes de fallback de cámaras**, 1.155.796 B de máster y 107,1 s de render nativo. El MP4 de 12.837.011 B, 6,000 s, tiene SHA **`2a68238b9a09c5743d7cf67a17eaa2a9900d6bab2e8375907611944089ed62b6`**. Descarga real mediante botón y diálogo Guardar en Brave coincide. El propietario confirmó la carpeta nativa aislada. No se eligieron rutas de proyectos reales.

Push utilizó ese resultado como fuente plana completa mediante un harness de consola que llama a `confirmOriginalVideoUpload`/`upload` existentes y su confirmación visible. **No certifica el selector normal de importación ni cero transferencias de originales en Push.** El render/compose/download sí se pulsaron en la interfaz real. Dos cues 0,30–2,75 s y 2,90–5,35 s; MP4 final 2.058.465 B, SHA **`42b01dd1f3fb26b60b8f9e6696f2425d4232f74454d0ccce233fd23822ba4c09`**. Mismo hash tras R2/nuevo worker. No es un nuevo caso vertical con fuente 360 raw.

Las primeras lecturas AX contenían el texto fallback del elemento multimedia, pero posteriormente `capVideo` y `resultVideo` alcanzaron readyState4/error0/duración6; reproducción y caption incrustado observados en captura real. **No hay un fallo confirmado de reproducción en ese aviso AX.** Se usó exclusivamente Montara en Retina; ningún control de ventanas del monitor externo.

Comparación de fotogramas reales: encuadre espacial concordante al inspeccionar las tres tomas, pero **no identidad de píxel**. Las muestras al segundo 1/3/5 dieron PSNR19,36/22,68/18,79dB. Los fundidos de exportación existentes duran 1,5 s y no están en el hover por toma; los proxies/comprensión también difieren. La primera correlación audio0,9148 ignoraba esos fundidos; el contraste contra la envolvente real da0,99998 sin desplazar el audio ni cambiar el test para ocultar el dato. No se modifican fades, sonido o color para forzar una certificación.

## Hueco de integración que impide cerrar V1

`watchNativeVideo`/`showResult` en `web/montara.js` muestran el MP4 nativo por URL de Companion y guardan el trabajo en sessionStorage. **No registran resultado Stage en el manifiesto de exportación del Engine.** La etapa export del proyecto QA permanece pending después del render local correcto. La única operación `local-result` existente corresponde a Full Session/Music, no admite resultados de Stage.

No se fabricaron manifiestos, recibos R2 ni un upload de entrada presentado como resultado. Tampoco se añadió un endpoint o cambió Companion bajo una certificación sin nuevas funcionalidades. Siguiente trabajo acotado necesario: contrato de aceptación de resultado nativo Stage, autorizado por Owner/workspace/proyecto/generación/dispositivo/trabajo, que reutilice archivado y descarga existentes; probar rechazo cruzado y cold recovery sin render. **La certificación global y consolidación MAIN permanecen NO GO.**

Pendientes adicionales concretos: integración visual de fundidos frente a hover si se exige igualdad completa de apariencia; exportación vertical representativa nueva con 360, keyframes arbitrarios y offsets más amplios/negativos; máster Music integrado en esta misma prueba; aceptación humana audiovisual y Linux `e2e_journey` con capturas revisadas. Los PASS previos acotados no cubren automáticamente estos casos.

## Despliegue seguro, cierre y recuperación

Backup privado consistente de 5 SQLite, 315 metadatos y 4 configuraciones JM; no se copian secretos al repositorio. Activación portal/broker sólo con cero leases. Intentos fallidos registrados: backup inicial demasiado amplio abortado y copia derivada retirada; cuarto env con pin viejo produjo rechazo de manifiesto y rollback200; enlace Engine viejo rechazado por `samefile`, reconstruido en bundle nuevo; declaración worker vieja causó receta500 y se corrigió con regresión. No se modificaron bundles ya publicados ni se relajaron validaciones.

Worker final de aceptación cerrado mediante Owner: ledger stopped, PID0/cgroup ausente, **0 workers JM activos**; originales y sesión Music anterior idénticos. Plan Stage idéntico tras cierre/reapertura, incluyendo velocidades y encuadres. Portal público `/healthz`200; aproximadamente14,4GiB libres. Broker512MiB/CPU200%/Tasks128, PrivateNetwork/DynamicUser y credenciales S3 sólo broker conservados. Sin MAIN/FER/Core/G14/Golden ni reinstalación Companion.

Rollback operativo privado: script de aceptación `activate.py`, acción `rollback`, vuelve a bundle JM6f94ea8/APIab348e8/renderer2b02cab. Primero cerrar trabajos mediante Owner y exigir cero leases; verificar inventarios y backup; restaurar **sólo las cuatro configuraciones JM** y activar portal/broker coordinadamente; verificar salud y nuevo worker. Nunca restaurar SQLite antiguos encima de proyectos nuevos, borrar R2 o devolver a un runtime que desconozca namespace/R2. Los MP4 locales y los resultados R2 siguen accesibles; rollback pierde la mejora VFR, no los medios. Se comprobó reversión real200 durante el gate fallido; no se ejecuta otra reversión innecesaria al final.
