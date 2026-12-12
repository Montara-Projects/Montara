# STATUS — laboratorio Chema / JM
Actualizado: 12/12/2026. Rama `fix/jm-companion-permission-timeout-20261211`.

## Runtime público exclusivo JM
- Portal/broker: `8f28e2bc08d0957fc384d7d1e1c1681a097c56e1`, base `9fe8690` + `6f32cb3`.
- Engine API `ab348e8`; renderer `2b02cab`; Mixer vendor `f15ff91`; Companion instalado 0.6.16.
- Perfil Mixer exclusivo JM `ad9169f73dca…`; resto de perfiles idénticos, sin reinstalación.
- Bundles inmutables/inventarios 3.086 entradas verificados; Health 200. VFR `eb9411f` NO desplegado.
- Broker 512 MiB / 200 % CPU / 128 tareas. Sin ampliar recursos; unos 20 GiB libres.

## Seguridad, cierre y conservación — PASS técnico
- Gen45: unidad/cgroup exactos ausentes; cierre por API de ledger tras checkpoint R2 sin evicción.
- Cinco SQLite y 2.941 JSON respaldados e idénticos; dos resultados originales leídos y verificados SHA desde R2.
- Concierto original intacto: 13 mezclas, 14 pistas, 13 canciones, 2 resultados. Pruebas sobre copia privada.
- Gen46–48: cierre Owner confirmado, todas stopped/PID0/cgroup ausente; cero reservas al finalizar.
- Dos sesiones temporales de aceptación revocadas; sesión Google del propietario conservada.
- Rollback privado a `6f32cb3` preparado/compilado, con gate cero reservas e inventario; no restaura DB vieja ni elimina R2.

## Brave habitual — verificado, certificación incompleta
- HTTPS público + sesión Google existente + Connect Companion: PASS real.
- Apply All: 1 POST para 13 canciones, 1.683 ms; aviso 3,2 ms. Operación total ≥6.771 ms por GET previo: objetivo FAIL.
- Save Mix POST 640,5 ms; aviso 3,9 ms. Mixer cacheado recuperó exactamente los controles de 14 pistas.
- Control nativo perdió foco y después falló/reinició (una llamada 295 s). Render/progreso/descarga en Brave PENDIENTES.

## Correcciones y concierto real por API
- `6f32cb3`: GET Mixer de metadatos sin hidratación R2; 5 muestras HTTPS, mediana 667 ms (antes 4.908 ms).
- `8f28e2b`: sondeo Session done no rearchiva preescuchas; Owner 16,5–21,1 ms; HTTPS mediana 1.154 ms, n=5.
- 44 tests + 4 subtests PASS en Mac y Linux; 35 Python/12 JS/PCM cero previos reutilizados, no repetidos.
- 13 mezclas atómicas por API en 1.005 ms; misma copia real de 53:44 / 14 pistas, sin importar/detectar otra vez.
- Companion real: canción 82,5 s, pan/ganancias/EQ/FX; MP3 3.302.921 bytes; 258 snapshots; DSP 82 s.
- Cero rangos/originales transferidos. Descarga idéntica; ffprobe estéreo 44,1 kHz/82,500 s y decode completo PASS.
- R2 readback + reapertura gen48 + descarga fría sin render: mismo SHA `9fb4fd70…`; cierre/limpieza confirmados.
- No GO global: falta repetir UI en Brave tras las dos correcciones; tiempos completos, cold tracks y p95 no certificados.

## Continuación y alcance
- [Informe y evidencias](JM_9FE_ACTIVATION_20261212.md): antes/después, incidencias y reversión.
- Próximo: recargar JM, recuperar concierto, medir guardado/reapertura y exportar desde Brave; sin reimportar ni reinstalar.
- MAIN, FER, Core, Golden References, renderer y vendor Mixer sin modificaciones.
