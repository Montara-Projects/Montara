# STATUS — laboratorio Chema / JM

## Push Read lyrics / Whisper — 29/11/2026
- Rama `fix/jm-push-whisper-20261129`; código desplegado portal+editor `ae504a1dd06947b90782c9a476087efc7e758b27`, conserva Captions `9a717df`.
- Causa: faltaban POST auto-read y GET status en ambas allowlists privadas; small estaba en HOME técnico, inaccesible al worker ProtectHome=yes.
- G04 f819e7d/9c989ad: se reutilizan AutoReadRunner/transcribe_sources y word timestamps; task=transcribe/vad_filter=False ya estaban activos. Sin rollback/cambio de Engine.
- Backend existente: faster-whisper 1.2.1, ctranslate2 4.8.4; no se instaló torch ni dependencias globales.
- Rutas exactas con sesión Owner, CSRF, workspace, generación y socket; payload solo modelo instalado, sin ruta arbitraria. Status informa modelos aprobados.
- Small raíz protegida: 486,212,372 bytes, una copia compartida de solo lectura y enlaces privados para los dos Owner roots JM existentes; ProtectHome intacto.
- Solo small habilitado; medium/large rechazados antes de descarga. Una identidad JM nueva necesita el mismo aprovisionamiento de caché antes de habilitarle reconocimiento; no certificar altas nuevas.
- Frontend conserva captions ante salida vacía/1–2 palabras/marcadores/repetición o tiempos inválidos; filtra word timestamps inválidos antes de Apply. La guarda no mide exactitud lingüística.
- Prueba REAL: fragmento autorizado de canción, original s9–29, 20 s; sin voz sintetizada. Engine→4 cues/38 palabras en 10.60 s iniciales.
- Repetición vía gateway autenticado real y socket: PASS, 7.33 s; intervalos 0–5.10 / 5.98–10.82 / 10.82–14.26 / 15.02–19.64, word timestamps válidos.
- cue_track previo intacto; otro Owner recibe idle, no resultados ajenos; CSRF/rutas/generación/modelos no instalados rechazados. Texto completo solo en evidencia privada.
- Linux regresiones: 30 PASS + 10 subtests PASS, 11.49 s. Node bridge PASS; 9 casos de calidad mínima + preservación/selección de modelos PASS.
- Despliegue solo portal/editor JM 8130; worker/broker sin reiniciar, worker bundle 8ee1413, Engine 2afcb03, Mixer f15ff91, Companions intactos.
- Postflight: health PASS, rutas privadas sin sesión 401; PIDs protegidos y 44 JSON de edición iguales. Libre final observado 2.32 GiB.
- Rollback preparado: restaurar copia privada de drop-in portal + release.env previos y reiniciar solo portal JM tras comprobar inactividad; caché small reutilizable puede conservarse.
- Informe: docs/lab/JM_WHISPER_PUSH_20261129.md; evidencia privada de fuente, timestamps y rechazo de accesos conservada. No publicar letra/audio.
- No se ha certificado cada palabra contra una letra de referencia ni realizado nueva aceptación humana Brave; no prometer precisión en cualquier canción/mezcla.
- Continuación: hard refresh JM → Push → Captions → Read lyrics, revisar palabras/timestamps antes de Apply. Si insuficiente: Text/Spread; captions previos intactos.
- Fuera de alcance: Whisper avanzado/separación vocal, zoom, Mixer, arquitectura, MAIN/FER/Core y otros módulos. No repetir auditoría histórica.
