# Music/Mixer — JM, 29/11/2026

## Candidato y alcance
Montara 296bde1 → **99db0ed**, Engine **e8d50a4** y Mixer **f15ff91** sin cambios. Rama `fix/jm-music-mixer-stability-20261129`. Solo JM; sin MAIN, Companion, nuevos servicios ni cambios de arquitectura.
G01 se usa como contrato integrado, G07 conserva los overlays de fuentes/preescucha aprobados y G08 como contrato de guardado/reapertura. El catálogo está en la rama de auditoría independiente.

## Bloqueos demostrados y corregidos
1. Brave importó tres WAV mediante WavPack lossless, pero Continue rechazó sus rutas: el validador comparaba el nombre comprimido con el WAV restaurado. Ahora comprueba el nombre `restored` exacto, con finalización y contención intactas. Se preserva la guarda histórica de previews de la sesión Owner; fuentes de otros propietarios siguen rechazadas.
2. Music generaba una cabecera Range vacía cuando no existía y el gateway no reenviaba el Range válido de mix-media: 416/503. Se omite la cabecera ausente y se reutiliza el validador estricto existente para mix-media.
El launcher usa una copia root-owned con SHA exacto del validador, dentro del runtime inmutable dedicado JM. Sin ampliar permisos.

## Pruebas reales
| Comprobación | Resultado |
|---|---|
| Baseline Linux audio projects/API/mastering/pan | 14 PASS, 44.15 s |
| Supervisor Mac | 9 PASS |
| Fuentes y Range Linux candidato | 12 PASS, 0.24 s |
| Owner/gateway/workspace/Engine reales aislados | PASS: carga WavPack→WAV, análisis, 3 previews, edición, mix render, recreación de worker y recuperación, mastering, Music import y Range |
| Integración audio Stage/Push | PASS de registro del máster en ambos borradores; no nuevo render de vídeo |
| Brave público autenticado JM | PASS: importación/roles/escucha independiente, Continue→auto-mix, reproducción, Make master→Result, reproducción y descarga completa |
| Guardado/reapertura visual / Full Session largo | PENDIENTE: recuperación verificada por API, no nueva aceptación visual ni de actuación real |

API: identidades sintéticas autorizadas por el harness Owner existente, no nueva prueba Google. Brave usa sesión Google ya abierta; no se sustituyen las pruebas entre sí. Fixtures: tres tonos de 8 s, no pistas personales.

## Evidencia
Informe privado de la VM: directorio de aceptación `jm-music-mixer-acceptance-20261129-final`, report.json y log contiguo. No incluir datos de usuarios.
- API mix.mp3: SHA-256 `21193170e72fa6b3f894de1ae7639e67d025704dbcff032dcf15dc705a6faf80`, 8.045714 s, decode PASS.
- API master.mp3: SHA-256 `0a50371d167af584de20c70f3303605c302d66a003b300645630daf31597801f`, 8.040000 s, decode PASS, -15 LUFS / pico -2.78 dB.
- Brave `JM Audio QA 2026-11-29.mp3`: SHA-256 `efc19fe4c8bf3e0fee5794dc35aa3cdbc86af5457b857787446a919814c7f45d`, 8 s, MP3 44.1 kHz estéreo, ffprobe y decode completo PASS. Descarga en Mac, 252 KB/Hecho observado.

## Activación y rollback
Cierre Owner confirmado en Brave; cero leases/workers activos antes de activar. Nuevo bundle y runtime dedicados, configs anteriores guardadas con permisos privados; solo portal/broker JM reiniciados. Health PASS y estados/PID de otros servicios idénticos antes/después. Bundle/Engine efectivos comprobados durante activación. Libre antes 1.24 GiB, después 1.23 GiB. No limpieza ni instalación de Chromium.
Rollback: cerrar mediante Owner solo cuando no haya trabajos activos; restaurar los tres archivos portal.conf, broker.conf y release.env del backup de activación (audio-99db0ede), daemon-reload y reiniciar únicamente portal/broker JM. Mantener los releases anteriores; no escribir sobre los bundles publicados.

## Reproducción y continuación
`tests/e2e_jm_music_mixer_contract.py`: ejecutar con Python del Engine, PYTHONPATH de Montara y Engine/site, MONTARA_TEST_ENGINE_ROOT apuntando al directorio engine y MONTARA_TEST_OUTPUT a un directorio nuevo. Requiere FFmpeg/ffprobe; reserva mínima inicial 1 GiB, durante procesamiento 768 MiB. Sin renders completos.
Continuar con cierre/reapertura visual del proyecto sintético, Full Session y referencia de mastering reales autorizados. No afirmar aceptación de sesiones largas, todos los FX ni exportación local Companion. Aviso de versión del renderer Companion preexistente conservado, no modificado.
