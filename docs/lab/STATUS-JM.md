# STATUS — laboratorio Chema / JM
Actualizado: 03/12/2026. Rama feat/jm-r2-private-media-20261130.

## Bloque E — PASS funcional Stage + Push
- A–D aceptados por el propietario; E reutiliza esas pruebas humanas y frío R2 G13. Sin nuevos import/sync/renders ni fase adicional.
- Runtime **19b7c9855a2af81900f6900b12ce1a375c556d6f**, Engine API **83e7088d40631db5cfb15c4933ad85800f7a330d**.
- Mixer **f15ff91c1b80fc5f157099dcd9451d958d553ae6**; Companion Mac **0.6.16**, renderer JM **5e8e4f3c4061684b605db5621edc8147ae877d16**.
- Referencia fijada: **reference/jm-stage-push-2026-12-03**, commit19b7c98; catálogo **G14**.
- Manifest/gitlinks coinciden; **3.076 entradas inmutables** verificadas. Worker30, Python3.11.18, DynamicUser/PrivateNetwork.
- Broker **512 MiB / CPU200% / Tasks128**; autoapagado conservado; **32,67 GiB libres** al verificar.
- **17 HTTP200 reales**: abrir Stage/Push, timeline/review/edit/captions/recipe y resultado existente. Owner/CSRF y gateway/broker reales.
- Stage: **15 tomas**, dos originales verificados, sin proxies en render; seis archivos de proyecto/edición idénticos tras abrir ambos proyectos.
- Stage MP4: **192.927.608 bytes /84,267007 s /H264 1920×1080/AAC estéreo44,1kHz**; decode completo vídeo/audio PASS.
- SHA Stage **cba470d9c9977cc8a0d57d743858535e2aca3293b77af1aeaa98f21f7dc4b6d0**: salida, Brave y recuperación Companion idénticos.
- Push: **6 cámaras /21 tomas /35 s**, 55 cues completos iguales al archivo guardado; 60 metadatos protegidos idénticos.
- SHA Push **ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239**, 14.760.795 bytes: gateway actual, catálogo R2 y Mac iguales.
- Cero POST de render en logs de E; ningún job nuevo Companion. Stage queda activo, fase guardada Result.
- **Almacenamiento:** Stage final se recupera de Companion/Mac; su hash no figura en catálogo R2. No afirmar archivado R2 de ese MP4.
- Push final y medios privados siguen en R2; se reutiliza el frío certificado G13, sin nueva evacuación/reinicio durante E.
- **19b7c98** conserva proof exacto: corrige AST3.11/3.12 sin relajar checks; interfaz/player/Engine/Companion no modificados en E.
- Informe y recuperación: **JM_STAGE_PUSH_GOLDEN_20261203.md**. Evidencias privadas fuera de Git; no nueva batería E2E general.

## Límites y backlog no bloqueante
- Medición comparable Save shot/Swap C4; mejoras UX aplazadas. No se optimizó ni rediseñó durante E.
- Archivado R2 del MP4 nativo Stage no certificado; recuperación aceptada es local en este Mac/perfil. No se añadió funcionalidad nueva.
- El informe histórico decía18 captions; documento actual guarda55 y se verificó íntegro, sin alterar texto/tiempos.
- No certifica otro equipo/Windows/notarización ni letra completa Whisper.
- MAIN, FER, staging236, Core, Companion y Dr Acid no modificados. No desplegar ni iniciar otra fase.
