# STATUS — laboratorio Chema / JM
Actualizado: 04/12/2026. Rama feat/jm-r2-private-media-20261130.

## Incidencia02 — eliminación de proyectos: PASS técnico
- Runtime **530d12ccc0c4c34e3e7e2aa7f5659b975a815a50**, sólo JM; worker35.
- Engine API **83e7088d40631db5cfb15c4933ad85800f7a330d**, Mixer **f15ff91c1b80fc5f157099dcd9451d958d553ae6**, rendererJM **5e8e4f3**; sin cambios.
- Delete Audio/Video deja de hidratar fuentes/cachés; conserva Owner/CSRF/generación/confirmación/revisión y bloqueo por actividad.
- Handler Video original mueve a Trash y conserva exportaciones; Audio sólo retira metadata. No purga objetosR2.
- Canal Owner existente retira recibos del conjunto activo sin perderlos; guardas/8MiB de lectura y render conservadas.
- HTTPS real con fixtures: Video200 con fuente ausente/plan9MiB (2,113s); Audio200 con fuente ausente/sinR2 (0,611s).
- Cierre34 confirmado/medios de prueba ausentes→reapertura35: catálogos actualizados, sin resurrección; original/exportación recuperados porSHA.
- **2.847 JSON preexistentes idénticos**; ningún proyecto real borrado ni recreado.31,58GiB libres.
- **86 tests PASS /34 subtests**, handlers Montara/Engine reales y regresiones Mixer/G14; no renders/import/sync de usuario.
- Consulta Session metadata-only restaurada: HTTP200/0,069s,14 pistas/24 canciones conservadas. No altera detección ni mezclas.
- Backups SQLite/configuración/metadata; cierre33/activaciónJM y otros servicios preservados. PrivateNetwork/DynamicUser; broker512MiB/200%/128.
- Rollback compatible preparado: portal/b3cfa73 +adaptadorR2 compatible530d12c. NO volver a b3 puro con recibosExports nuevos.
- Informe: **JM_PROJECT_DELETE_20261204.md**. Prueba visual Brave pendiente; no se declara PASS humano.

## Transferencias y Companion
-14/14 Opus de la sesión actual enR2:382.804.808bytes. Son preescuchas pequeñas; no WAV originales enteros.
- WAV original sintético1.644bytes subido por init/PUT/finish HTTPS y SHA R2 PASS; no nuevos originales reales.
- Medidas del usuario: setup165–173s/upload75–96s/finalize21–26s; rendimiento de preescuchas requiere fase focal.
- Selector explícito original/pequeño por importación registrado como pendiente; no se cambió interfaz en esta reparación.
- Companion JM0.6.16/Engine5e8e4f3:health200, CORS exactoJM, OPTIONS204/Private-Network=true. Sin reinstalar/modificar.
- «Blocked» de Brave sigue sin motivo/URL verificable; `/health` escrito solo en consola es un errorJS, no un test.

## Referencias conservadas
- Corrección Mixer **b3cfa73** íntegra; informe **JM_MIXER_RECOVERY_20261203.md**. No restaurar IDs que el usuario ya retiró.
- G14 fijada en **reference/jm-stage-push-2026-12-03**, Montara **19b7c98**; no se mueve esa referencia.
- G14 Stage:15 tomas; SHA MP4 **cba470d9c9977cc8a0d57d743858535e2aca3293b77af1aeaa98f21f7dc4b6d0**,84,267007s.
- G14 Push:6 cámaras/21 tomas/55cues; SHA **ab1ed7be00f562cc52b036b81fb0de76353dd86af2e7aad58b3d2dbbaee77239**,35s.
- Stage final sigue Companion/Mac, no afirmar archivadoR2 inexistente; Push final y medios enR2.
- G14 **JM_STAGE_PUSH_GOLDEN_20261203.md**; A–D humanos y E técnico previos reutilizados, sin repetirlos.
- Web/app/AudioProjects store/Engine/Mixer/proof intactos frente a b3; sin cambios UI/player/Companion/MAIN/FER/staging236/Core.

## 07/12 — Owner R2 y benchmark Brave
Candidato local dea5878: namespace exclusivo JM para nuevos Owners, 65+62 pruebas/subpruebas Linux y aislamiento real 2 workers + R2 SHA PASS. Activación/rollback y admisión pública pendiente. HTTPS público 42be275: 5 Save y 5 Swap HTTP200, medianas diálogo Save0,862s/miniatura6,337s y Swap2,563s. Prioridad refresh post-save, no cuello principal en Engine. Ver JM_OWNER_NAMESPACE_AND_HTTPS_20261207.md. Cierre QA gen7 bloqueado por herramienta, pendiente comprobación; no tocar otros Owners.

## 07/12 — siguiente gate
Activación R2 dea5878 NO GO temporal: worker QA gen7 activo, cierre/archivado no confirmado, bloqueo de herramienta anterior respetado. Checklist de activación y rollback compatible: JM_OWNER_NAMESPACE_ACTIVATION_GATE_20261207.md. Candidato frontend independiente 0b2bc87, 29 Node PASS, una comprobación adicional read-only de toma Stage a 300ms sólo si falta miniatura; revisión y generación preservadas. Nuevo benchmark público pendiente. Runtime 42be275 sin cambios.

## 08/12 — candidato conjunto de release
a2dffae integra admisión R2 y refresh visual en rama local fix/jm-release-candidate-20261208. 29 Node +21 Python +7 subtests PASS. Ver JM_RELEASE_CANDIDATE_20261208.md. Activación NO GO: worker QA gen7 activo; no forzar cierre ni reiniciar. Benchmark HTTPS candidato pendiente. Runtime 42be275.
