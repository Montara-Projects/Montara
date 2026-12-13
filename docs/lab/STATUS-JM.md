# STATUS — laboratorio Chema / JM
Actualizado: 13/12/2026. Rama `fix/jm-companion-permission-timeout-20261211`.

## Runtime público exclusivo JM
- Portal/broker: **0297cb5b2e36dffc1948bbe8e729ce52b2201cc8**, sobre e509/f706/8f/6f/9fe.
- Engine API ab348e8; renderer 2b02cab; Mixer vendor f15ff91; Companion 0.6.16 / perfil JM ad9169f73dca….
- Bundle inmutable 3.088 entradas verificado sin privilegios; salud local/HTTPS 200 y TLS válido.
- Broker 512 MiB / 200 % / 128 tareas; worker 6 GiB / 600 %, PrivateNetwork/DynamicUser intactos; otros perfiles sin cambios.

## Brave habitual + HTTPS + Companion — PASS funcional de esta ruta
- Sesión Google existente, copia real: 13 canciones / 14 pistas / 53:44, sin reimportar ni detectar.
- Export real en 8f: canción 82,5 s / 14 originales locales, pan/ganancias/EQ/FX; DSP 63,6 s y progreso real.
- Cero POST originales/segment; sólo MP3 final hacia JM/R2. No certifica exportación de las trece canciones.
- Download real: 3.302.921 bytes / SHA f016ec232833…; estéreo 44,1 kHz / 82,500 s; decode completo PASS.
- Evicción/readback R2; reapertura gen54 en 0297 y recuperación HTTPS del mismo SHA, sin render nuevo.
- Trece mezclas coinciden con los controles; resultado QA conservado; ninguna petición fallida en 0297.

## Rendimiento y correcciones medidas
- f706: Save completo 700–926 ms / mediana 819 ms / n=5; Apply All 898 ms / un POST / 13 canciones.
- Feedback 1–3,2 ms; Mixer cacheado 194–256 ms / n=5, mediciones f706 cuyo cliente/handler sigue vigente.
- e509 retira chown redundante del catálogo, conserva permisos de archivos restaurados y prueba de UID.
- 0297 limita Music a su job; songs/local-plan son metadatos. Vídeo, recibos y permisos siguen verificados.
- Mixer frío: e509 80,16 s → 0297 **44,04 s**, n=1 por candidato; 14/14 pistas HTTP200.
- Owner mediana de 14 pistas: 15,44 s → 2,55 s. POST songs 12,01 s → 736 ms; GET local-plan 5,52 s → 617 ms.
- API real en Brave, JSON incluido: songs 1,04 s / plan 618 ms / pins coincidentes; MP3 existente 8,13 s / mismo SHA.
- 0297: **62 tests+4 subtests PASS Mac/Linux**; e509 48/48; 13 JS anteriores reutilizados, sin repetir DSP.
- Fluidez global parcial: primera carga 44 s; actividad real del render <500 ms no certificada en 0297.

## Cierre, conservación y reversión
- Gen 45–54 stopped al finalizar; cero reservas/PID0/cgroups ausentes; cierres por Owner, nunca forzados.
- Original idéntico: 13 mezclas / 2 resultados. QA conservada; Resume latest vuelve al original.
- Gen 54: cero medios gestionados locales / temporales R2; recibo final SHA/tamaño correcto.
- Backups consistentes SQLite / configuración / 3.865 JSON previos + 4 metadatos críticos por candidato.
- Rollback a e509 preparado/compilado; no restaura DB antiguas ni borra R2.
- VM arrancada con autorización tras encontrarla detenida; autoapagado intacto, unos 18 GiB libres / cero OOM.

## Continuación exacta y alcance
- [Informe/evidencias](JM_9FE_ACTIVATION_20261212.md): perfilar validación/recuperación R2 restante sin quitar controles.
- Medir preparación en próxima exportación necesaria; no repetir importación/mezcla certificadas.
- MAIN, FER, Core, Golden References, VFR eb9411f y Companion habitual sin modificaciones.
