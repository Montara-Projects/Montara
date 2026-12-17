# STATUS — laboratorio Chema / JM
Actualizado: 17/12/2026. Rama `fix/jmlab-large-edit-plan-20261216`.

## Runtime LAB-JM
- Portal/broker/frontend activo: **c7bd17b2faaa577f30ef7fe9c059dbb77b8b1bfc**.
- Engine API: **6cafc9889556a939462f67f146abe162aa258670**, rama `fix/silent-camera-sync-20261216`.
- Renderer nativo aprobado **f79750d9836ab11874047361b720901620ff2dc2**: core y receta idénticos; sin nuevo instalador.
- Cambios publicados en ramas y activados sólo en LAB-JM; no integrados en main.

## Sincronización automática — aceptación real
- **PASS:** cámara silenciosa sincronizada desde Brave sin escribir tiempos ni confirmar fotogramas.
- Primero propone timecode/reloj; si no es fiable, compara movimiento visual entre cámaras.
- Verifica coincidencia global única y varias ventanas separadas; rechaza imagen constante, señales ajenas y repetición ambigua.
- Cuatro ventanas de la toma real coinciden: desfase relativo −74,66 s, dispersión 0,04 s; una segunda cámara corrobora el resultado.
- Offset contra el máster −0,820544 s. Muestreo 25 fps; la dispersión no representa una garantía absoluta de precisión.
- **PASS:** las tres cámaras quedan admitidas por la selección normal; cero exclusiones, sin forzar cobertura ni audio.
- **PASS Brave:** «Synced automatically» y Continue; persiste tras recargar. Controles manuales opcionales cerrados en Avanzado.
- Primer cálculo real sin precalentar caché del propietario: aproximadamente 2 min 30 s; no certifica otros tamaños o cámaras.
- Conservados por SHA los dos planes guardados. Sólo sincronización y estado stale de etapas posteriores actualizados por el trabajo normal.
- Detección de cámaras fijas y movimientos existentes conservados; Automatic ya no borra los roles detectados.

## Preparación, cancelación y validación
- Recuperación visual dedicada por proyecto/página, single flight y lock; no repite ingest ni sincronización de audio.
- Cierre de página y lease de 120 s solicitan cancelación cooperativa; FFmpeg cancelado se termina y recoge.
- Linux: **186 Engine +20 Montara /24 subpruebas PASS**. JS dirigido: **8 PASS**.
- Activación: worker idle detenido por broker; snapshot consistente y rollback; proyectos/planes/sync idénticos durante el cambio.
- Servicios finales activos en el mismo bundle; proyecto recuperado en worker nuevo de generación 10.
- Disco externo ausente: **pendiente** nuevo montaje/render con originales y revisión visual del resultado final.
- MAIN, FER, mezcla DSP y Companion intactos; no declarar aceptación E2E completa.
- Evidencia: [sincronización automática](JM_AUTOMATIC_SILENT_SYNC_20261217.md).
