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

## 14/12/2026 — P0 preescucha (candidato aislado, NO activo)
- Base local ec95538; interacción 2c34617. Registro real de la sesión de 24 canciones/15 pistas: preescuchas 90–192 s.
- Reutilización exacta por revisión del MP3 y su waveform; recuperación R2 del resultado exacto o fuentes registradas, sin hidratar históricos.
- DSP incremental sólo para escucha: entrada PCM/estado de filtros/parámetros efectivos + código vendor; buses y master originales, export final/Companion intactos.
- Una ventana PCM/análisis reutilizable por Owner (768 MiB), memo DSP 1 GiB, reserva disco 4 GiB, exclusión de scratch de R2 y limpieza con barrera idle/compute.lock.
- Cola de navegador de canciones seleccionadas con mix guardado; máximo un hijo por Owner, Play prioritario, abrir Mixer/exportar interrumpe la preparación; estados honestos por canción.
- Fixture Mac 15 pistas/24 s: EQ de una voz, recalcular todo 32,44 s vs incremental 12,80 s; 14/15 bloques reutilizados; PCM decodificado SHA idéntico. Frío 26,82 s vs base 23,03 s (coste de crear caché).
- Evidencia: [mediciones](evidence/20261214/jm-audition-performance.json), [fixture reproducible](evidence/20261214/jm-audition-exact.py).
- 105 Python +4 subtests/10 JS dirigidos PASS; falta certificación en VM Linux/Brave, sesión real larga y cierre con cola. VM encontrada TERMINATED, sin modificar configuración/servicios/proyectos.
- Gate Linux posterior: **121 Python +34 subtests /9 JS PASS** (120 de una ejecución y 1 reejecutado con fixture vigente, sin cambiar producción). Fixture antiguo instalado sin track.file reproducía fallo en ec95538.
- Linux canción completa15 pistas/24s: cambio EQ recálculo16,34 s vs incremental11,76 s;14/15 bloques, PCM exacto y mismo SHA que Mac. Frío16,32 s vs primera medición sin caché50,06 s (no extrapolar, no comparación controlada de frío).
- VM existente arrancada para QA aislada; JM ec95538 sin activación del candidato. Falta Brave real y cierre con cola.
