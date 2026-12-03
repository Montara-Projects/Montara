# STATUS — laboratorio Chema / JM
Actualizado: 03/12/2026. Rama feat/jm-r2-private-media-20261130.

## Music/Mixer — recuperación técnica PASS del proyecto existente
- Código publicado y desplegado sólo JM: **b3cfa736c709fa913aa10a17f46500fd8e2352d9**.
- Engine API **83e7088d40631db5cfb15c4933ad85800f7a330d**, Mixer **f15ff91c1b80fc5f157099dcd9451d958d553ae6**, renderer JM **5e8e4f3**; sin cambios.
- GET409: registro62 íntegro,15 previews ausentes y sin catálogoR2; no se atribuye sin pruebas la desaparición a un proceso concreto.
- Recuperados15 fragmentos desde originales localizados por Companion; ventana38,043574s, offsets/channels/rate del manifiesto. Originales intactos.
- Tras recuperación: GET200/rev62,15 WAV descargados por HTTPS y decodificados íntegros; controles y Session intactos.
- Save ahora separa fuentes de la caché mutable Session usando Uploads privado existente, deduplicación y publicación verificada.
- Gateway verifica archivadoR2 de las fuentes guardadas antes de confirmar Save; no fallback local ni permisos relajados.
- Mismo proyecto **62→63**,15 controles y15 fuentes conservados;100.665.300 bytes con SHA/recibosR2 reales.
- Guardado y15 descargas/decodificaciones posteriores PASS; resolver G14 anterior abre correctamente el registro nuevo.
- Cierre Owner30 confirmado, backups SQLite/configuración/proyecto; portal/broker JM actualizados, worker31 aislado.
- Cierre Owner31 confirmado: cero WAV guardados locales; reapertura fría32 desdeR2 PASS, mismo registro63 y15 fuentes/SHA.
- **43 tests PASS +20 gateway PASS/30 subtests**, comparación RED contra G14 falla en los dos defectos. Sin renders nuevos.
- Web/app/Engine/Mixer/proof idénticos;66 metadatos protegidos Stage/Push intactos. Otros servicios conservan PID/estado.
- 45 descargas HTTPS/decodes PASS; nombre/tipos/master/controles/creación y Session íntegros.32,30GiB libres.
- Informe: **JM_MIXER_RECOVERY_20261203.md**. Evidencias privadas fuera de Git; prueba visual Brave pendiente.

## Referencia estable G14 — Stage + Push
- G14 permanece fijada en **reference/jm-stage-push-2026-12-03**, Montara **19b7c98**; no se mueve esa referencia.
- A–D aceptados por propietario; E certificó17HTTP200 y proyectos/editores/resultados existentes sin nuevos renders.
- Companion Mac **0.6.16**, perfil JM renderer **5e8e4f3c4061684b605db5621edc8147ae877d16**, sin reinstalación/modificación.
- Stage:15 tomas,2 originales verificados; MP4 192.927.608bytes/84,267007s/H264 1920×1080/AAC44,1k estéreo.
- SHA Stage **cba470d9c9977cc8a0d57d743858535e2aca3293b77af1aeaa98f21f7dc4b6d0**; salida/Brave/Companion iguales.
- Push:6 cámaras/21 tomas/35s/55 cues;SHA **ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239**.
- Push final y medios privadosR2; Stage final sólo Companion/Mac, no afirmar archivadoR2 inexistente.
- Recuperación G14 documentada en **JM_STAGE_PUSH_GOLDEN_20261203.md**; rollback debe conservarR2 y datos actuales.
- Broker512MiB/CPU200%/Tasks128; DynamicUser/PrivateNetwork y autoapagado conservados.

## Límites
- Pendientes previos: medición C4, archivadoR2 del MP4 nativoStage y certificaciones ajenas a este alcance.
- No se reparan aquí otros proyectos históricos sin originales verificables ni la incidencia separada de borrado.
- MAIN, FER, staging236, Core, Companion, Stage, Push e interfaz no modificados en esta recuperación.
