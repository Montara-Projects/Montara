# STATUS — laboratorio Chema / JM
Actualizado: 01/12/2026. Rama feat/jm-r2-private-media-20261130.

## Público LAB-JM — recuperación R2 PASS
- **Montara 5c95954 / Engine cac3f6e / Mixer f15ff91**, bundles inmutables activos sólo JM.
- URL: https://montara-lab-jm.memoriainvalida001.workers.dev/urano/v1/native/
- MAIN/FER/staging236/Companion/Core415 sin cambios de esta intervención.
- Importación/render públicos anteriores conservados; **ningún nuevo render ni importación**.
- Caso frío real: sin medios locales → R2 → nueva generación → reapertura → descarga HTTPS **200**.
- **26.037.530 bytes**, SHA idéntico 949376360432102e096b622007d42aff2c967111fa5fd8c30b04c6649f0d74ab.
- Recuperación **7,90 s**; H.264 1920×1080 + AAC, 12 s; decode completo PASS.
- Cortes/encuadres/ajustes/artefactos/editor-state y campos de proyecto idénticos.
- QA sin captions aplicados; no se declara nuevo PASS de composición/Whisper.
- Cierre autenticado 200, ledger stopped, cgroup vacío, **0 medios locales QA**, catálogo R2 intacto.
- **33,207 MiB** liberados según filesystem; libre final **39,317 GiB**.

## Causa y corrección
- R2 restauraba bytes/mtime pero root retenía propiedad 0600; UID reutilizado podía no leerlos al arrancar.
- 55dc7c2 restaura propiedad privada antes del arranque; RED/GREEN R2+UID real+ffprobe PASS.
- Engine f1814f2/cac3f6e recupera manifiesto exportado del mismo proyecto en idle, sin forzar stale→done.
- bbed608 fija Engine; 5c95954 documenta y verifica vínculo exacto de bundle/Engine.
- **32 PASS Mac**, **20 storage/lifecycle + 5 Engine PASS Linux**, sin skips.
- Bundle inicial mal enlazado: guard rechazó arranque; rollback R2 seguro y nuevo bundle verificado.
- Backup SQLite consistente y configuración privados; nunca editar ledgers manualmente.
- Broker **512 MiB / CPU200% / Tasks128**, ProtectSystem strict y rutas exactas JM conservados.
- Worker **PrivateNetwork/DynamicUser**, credenciales R2 sólo host, Owner/CSRF intactos.

## Aceptación y continuación
- **PASS técnico público de recuperación**; sesión QA autorizada, no nuevo login Google humano.
- Pendiente aceptación personal del propietario en Brave; **no declarar todavía estable**.
- Rollback compatible R2 2033397/e8d50a4 y 6535009 conservados; jamás VM-only con medios sólo remotos.
- Cierre largo puede exceder reply mientras checkpoint sigue: esperar confirmación; UX pendiente aparte.
- Informe: JM_R2_DOWNLOAD_RECOVERY_20261201.md y evidence/JM_R2_DOWNLOAD_RECOVERY_20261201.json.
