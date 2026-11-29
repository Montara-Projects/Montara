# STATUS — laboratorio Chema / JM

## Auditoría histórica — 29/11/2026 (sin implementación ni despliegue)
- Rama independiente: `audit/golden-references-20261129`, desde main `7113fd2801558cc31bf9b2c1bfab360c7faa40ca`.
- Entrega: `MONTARA_GOLDEN_REFERENCES.md`; reutiliza el catálogo previo `7d18b1e` y 13 tags `reference/*`, sin moverlos.
- Fuente: GitHub PR/ramas/commits/releases/Actions, documentación e hilos de aceptación; no se han ejecutado renders ni baterías.
- Mejor baseline combinado: Montara `67f7f35` / Engine `9af275b` / Mixer `f15ff91`; run `44648721758`, 6/6 jobs SUCCESS.
- Logs contrastados: Stage 80,033 s 1080p; Push 30 s vertical/captions manuales; Mix 80,033 s; Engine 226 tests seleccionados PASS.
- Editor original multiplataforma: `f819e7d`, run `41797641824`, cinco modos por Windows/macOS; no certifica letra cantada.
- Audio real: #317, 24 MP3/mezclas HUMAN PASS; persistencia per-song JM #379/#384 HUMAN PASS. No extrapolar a todos los modos.
- Multicanción: tag `0dfd083`, dos MP4 91 s reportados; Engine `34c338d` no resoluble en GitHub consultado. Recuperar fuente antes de reproducir.
- Whisper: no golden acreditado de canción completa; separar captions escritos/composición, voz sintética y lectura automática de canto real.
- #422 run `45900372144`: Stage/Push/Engine/container verdes; Session/Mix rojos. #416 run `45721038273`: Session rojo.
- Logs: #422 Session 404 local-plan + buffering (2 failed/524 passed), Mix timeout UI; #416 `Please use browser.new_context()`. No atribuirlos sin más a info/Companion.
- Continuar por esos tres fallos, páginas 2–3 de éxitos E2E y fuente Engine multicanción; no repetir auditoría general.
- Aclaración expresa del propietario: auditoría primero; implementación después, en fase separada.
- No se han inspeccionado o cambiado runtimes vivos; Git main, runtime, overlays y aceptación humana siguen siendo fuentes distintas.
- Trabajo previo de Push/Companion en su rama y cambios locales pendientes conservados; no se fusionan con esta auditoría documental.
- MAIN, FER, JM, Core, servicios, datos, autenticación y Companions: sin cambios durante esta fase. Rollback de producto no procede.
- Recuperación siguiente chat: leer el catálogo y su sección «Cobertura y punto exacto de continuación»; no reauditar todo ni desplegar tags antiguos.
