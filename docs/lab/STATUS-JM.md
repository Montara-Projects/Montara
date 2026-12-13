# STATUS — laboratorio Chema / JM
Actualizado: 13/12/2026. Rama `fix/jm-companion-permission-timeout-20261211`.
## Runtime público exclusivamente JM
- Portal/broker/fuente: **6f94ea8bfe36adf1ea2a6ec7eac3b8654160d9ee**; bundle inmutable /3.091 entradas verificadas.
- API Engine ab348e8; renderer2b02cab; Mixer f15ff91; Companion0.6.16 /adaptadorJM ad9169f73dca… intactos.
- Broker512MiB/CPU200%/128 tareas; PrivateNetwork/DynamicUser; S3 sólo broker; política exacta de escritura intacta.
- MAIN, FER, Core, Golden References y perfiles/instalaciones Companion sin cambios.

## Mixer / Full Session — aceptación real Brave
- Copia aislada existente13 canciones/14 pistas; Google real ya autenticado; sin nueva importación/detección/render.
- Frío R2: **16,24→9,2394s (−43,1%)**, n=1/versión;14 pistas listas;15HTTP /0errores.
- Último cuerpo7,902s; preescuchas10.483.500B; hash331,2ms; análisis0ms/cachehit.
- Codec limitado a2; comparación real2,816vs3,584s y PCM/SHA de todos los canales idénticos.
- Caché: mediana264,2ms /6muestras; cinco228–314ms, primera606,9ms;0HTTP y ajustes idénticos.
- **No certificar todas las reaperturas <500ms**: pico inicial607ms registrado; no SLA nuevo.
- Feedback de apertura28,7ms. Feedback render58,3ms /Save0,82s /ApplyAll0,90s anteriores conservados, sin repetir.
- Mezcla nativa14originales sin transferirlos y resultado SHAidéntico: PASS anterior conservado; DSP no modificado.

## Contexto, R2 y recursos
- demo_start verifica identidad/catálogo pero no hidrata vídeo; Stage lo recupera al solicitarlo por Owner.
- Stage frío técnico HTTPS: admisión3,244s /status3,385s;2cámaras/SHAidénticos/15tomas/plan intacto; cerrado.
- Validación completa de catálogo una vez bajo lock; sin cachear comprobaciones de symlinks/seguridad.
- Lote actual:4lecturas hasta128MiB,2para mayores;2plazas R2 globales conservadas; no prefetch de otras canciones.
- Readback SHA completo con buffer1MiB, sin segunda copia a disco; ninguna retirada antes de verificar R2.
- Broker memory.peak179,84MiB; frío anon65,01/file106,5MiB; CPU103,25%;0max/0OOM; vuelve a69,82MiB.
- Worker memory.peak114,64MiB /CPU35,3%; no ampliar recursos ni extrapolar capacidad multiusuario.

## QA y cierre
- **71Python +9subtests /18JS PASS Mac y Linux**; no nueva suite global e2e_journey ni aceptación humana.
- Gen64stopped/cgroupausente;0reservas/medios locales gestionados/descargas R2 pendientes; HTTPS200.
- Original, QA y configuración idénticos; MP3anterior con mismoSHA; Latest restaurado al original.
- Backup consistente5SQLite/3configs/metadatos; rollback compatible31b3a18 preparado, sin restaurar DB/borrar R2.
- InventarioSHA b3ccc16dc85c…; referencias privadas/artifactos preservados; disco15,24GiB libre.

## Referencia acotada y continuación
- Referencia funcional Mixer/Full Session6f94ea8; objetivo frío PASS; pico cache607ms documentado.
- [Informe y recuperación](JM_MIXER_FINAL_20261213.md), [evidencias](evidence/20261213/jm-mixer-final-20261213.json).
- Siguiente fase separada: gate Linux/ancestralidad retime plano y contratos360/VFR/velocidad; no se cambiaron pins.
- Consulta remota cd7bc764…ab348e8:404, ancestralidad no confirmada; recuperar referencia antes del gate Linux.
