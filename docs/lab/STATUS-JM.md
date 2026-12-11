# STATUS — laboratorio Chema / JM
Actualizado: 08/12/2026. Rama fix/jm-release-candidate-20261208.
## Runtime JM — activado, certificación pública en curso
- Montara c808937; API Engine83e7088, renderer5e8e4f3, Mixerf15ff91; Companion0.6.16 intacto.
- Bundle inmutable verificado; namespace dea5878 + refresh Stage + cierre largo/generación8c1e31c.
- Portal/broker coordinados, healthz200. Broker512MiB/200%CPU/128tareas.
-41 raíces históricas congeladas; nuevos Owners bajo namespace exclusivoJM. Sin escritura global /var/lib/private.
- Rollback inmutable dea5878 conserva namespace y lista legacy; PASS público de reapertura R2-only bajo rollback y retorno al candidato.
- Backup consistente SQLite/configuración;4.623JSON respaldados.3.330 metadatos de proyectos/sesiones idénticos.
- Servicios protegidos sin cambio. MAIN/FER/staging236/Core/G14 intactos.
## P0 cierre — PASS real
- Worker sintético gen7 cerrado sólo vía Owner autenticado; ledger stopped/cgroup vacío.
-72 medios/37.841.177bytes verificados SHA desdeR2;66 metadatos idénticos; sesión temporal revocada.
- Runtime42 devolvió503 por cierre largo; confirmación broker/R2 posterior correcta,126,909s incluida verificación.
- Otra sesión cerrada desde Brave por el botón Owner: confirmación visible de cierre seguro; cero leases antes de activar.
## Pruebas de integración
-48tests +21subtests Linux PASS;26Node focalizados Mac PASS. Sin repetir E2E completos.
- Admisión pública de2Owners nuevos/R2cold/isolation: PASS HTTPS:2Owners,2fuentescadauno,SHAcold idéntico;cruzado403/CSRF403;cierres202→200.
- Brave frío5Save/5Swap PASS,10aislamientos:Saveimagen3619,79ms(-42,88%);Swap2557,46ms. Línea base Saveimagen6336,81ms;Swap2562,69ms.
- Precisión2b integrada sobre API83 en d98e449:37Linux+10MacPASS;paridad preview/original en curso, no desplegada.
- Cierre finalQAgen9 confirmado,cgroup vacío,0medios locales gestionados,0workers;5sesiones temporales revocadas.
## Referencias y continuidad
- G14 inmutable: reference/jm-stage-push-2026-12-03. No se altera.
- Stage final G14 permanece Companion/Mac; no afirmar R2 de ese MP4. PushG14/R2 conserva evidencia previa.
- Detalle: JM_RELEASE_CERTIFICATION_20261208.md. Ninguna aceptación humana nueva atribuida a tests sintéticos.

## 08/12 — precisión pública y siguiente gate D
Runtime 3f8708c / API9a25f8c / renderer2b02cab confirmado. HTTPS full-shot 3 ventanas exactas + recipe pública→wrapper nativo129frames/4,30s, SHA f8278d79..., cierre3,47s y revocación PASS; G16 referencia acotada, no Golden general. 71 regresiones PASS/5 FAIL heredadas360 confirmadas en83e7088. VFR una muestra PASS; retime0,5/2 FAIL reproducido y candidato plano cd7bc76 33PASS local, sin deploy. Pendiente resto D y V1. Consolidación MAIN preparada no activada (27 drop-ins MAIN vs3 JM; comparación Git local 169archivos/124commits). Informes JM_D_PRECISION_CERTIFICATION_20261208.md y JM_MAIN_CONSOLIDATION_PREPARATION_20261208.md. 0workers/28GiB; no cambios en MAIN/FER/Core/Companion ni proyectos reales.

## 08/12 — V1 retime candidato activo y HTTPS
e466629 / APIab348e8 / renderer2b02cab / Companion0.6.16 / Mixerf15ff91. 12/12 ventanas retime 360/Reel planas y esféricas PASS temporal Mac/Linux; 124 Engine Mac PASS (84 deselected), 54 Engine Linux PASS, 111 portal Linux +30 subtests, 115 Node PASS, Session buffer Brave Mac PASS. Fixture pruebas reparado sin relajar controles. 126 core proof PASS. Despliegue exclusivo JM con 3455 metadata SHA idénticos, namespace/servicios protegidos intactos, rollback3f8708c preparado. HTTPS 4 ventanas inicio9/30frames/1s audio PASS (Stage360 0,5/2 y Push plano0,5/2), cierre4,075s/revocado/0workers. No certificación VFR general ni aceptación humana; referencia técnica local no Golden general. Ver JM_V1_RETIME_PUBLIC_20261208.md. P4/P5 bloqueados por gate humano y consolidación. 27GiB libres al despliegue.

## 08/12 — P0 importación: finish frío R2
15 registros completos compactos con recibos catálogo y tamaños iguales, todos sin bytes locales; finish500 confirmado sf.info. Candidato local fix/jm-cold-upload-finish-20261208 52 PASS Mac /86 PASS+30 subtests Linux. Recuperar sólo Uploads/id antes de finish, guard missing/decoder409. No retransferir ni borrar. Runtime e466629 intacto; worker real activo durante diagnóstico. Cierre seguro/activación/prueba pública pendiente. Ver JM_COLD_UPLOAD_FINISH_20261208.md.

## 08/12 — P0 sesión y finish frío desplegados
2d26e90 / ab348e8 / renderer2b02cab / Companion0.6.16. 77 Mac+2subtests y111 Linux+32subtests PASS, 4065 metadatos SHA iguales, SQLite backup íntegro. HTTPS sintético: refresh estable, versión200/CSRF inválido403, 2/2 Opus cold replay mismo id/SHA/metadata, 0 bytes retransmitidos, cierre2,482/2,537s y revocación PASS; 0 workers. Candidato activo sólo JM, rollback e466629 preparado. VM arrancada para aceptación. Pendiente prueba humana con15 pistas reales; no certificar Golden general. Ver JM_UPLOAD_SESSION_PUBLIC_20261208.md.

## 08/12 — P0 Mixer local
Falso mismatch f15ff91 por bundle sin Git; además adaptadores locales antiguos. 09aded1 candidato manifiesto/adapter SHA/perfil JM separado/guard contra transferencia masiva por incompatibilidad; firma MP3 local y reuse reparados. 49 PASS Mac,118 Node PASS; mix sintético3 pistas exacto audio decodificado, no DSP servidor al reutilizar. Perfil Mac preparado e inactivo. Runtime2d26e90, worker real activo en último check; sin despliegue, gate cierre y prueba HTTPS pendiente. Ver JM_LOCAL_MIXER_COMPATIBILITY_20261208.md.

## 09/12 — Mixer local activo
09aded1/ab348e8 activo sólo JM, 4105 metadatos preservados, 77 stopped/0workers, 26GiB. VM arrancada tras apagado del08/12 18:40 CET. Perfil JM Companion0.6.16 activo, default conservado; f15ff91 + adapter3ddf34a coinciden servidor/Companion. Prueba HTTP local real 3 originales,9s MP3 en6,1s,362578 bytes, decode y SHA originales PASS, adapter incorrecto409. Pendiente HTTPS integrado y aceptación humana 15 pistas, R2 de sesión real no certificado tras reinicio. Rollback2d26e90 y backup Companion disponibles. No MAIN/FER/Core.

## 09/12 — P0 Mixer: superposición efectiva
Usuario vuelve a recibir mismatch después de activar09aded1. Health Companion JM y bundle coinciden f15ff91/adapter3ddf34a; journal real gen41 local-plan200. Worker entry importa incondicionalmente overlay MAIN 21/11 con full_session.py y mixer_adapter/session.py antiguos: Git lookup vacío, oculta corrección. Candidato c54f506 integra full/session/recovery de overlay con funciones de Mixer local nuevas y conserva single_song/track_types del bundle, mantiene overlay source-access y MAIN intacto; funciones de detección instrumental, sugerencias, recuperación, PCM cleanup y child -P preservadas. Mac58 PASS, Linux57 PASS + retry1 PASS (fixture umask, b3154eb), manifiestos PASS, importación efectiva del candidato real y child -P f15ff91/adapter3ddf34a PASS. No es arranque real de worker ni HTTPS E2E. Bundle preparado, no activado; worker real gen41 sigue activo, 26GiB. No cambios Companion/MAIN/FER/Core. Próximo gate: cierre seguro autorizado, backup y rollback09aded1, activar sólo JM, verificar local-plan y resultado desde worker público efectivo antes de prueba humana.

## 09/12 — Mixer efectivo activado y HTTPS PASS
c54f506/ab348e8 activo JM. Reinicio autorizado incidente gen41 ready/sin hijos; respaldo20 metadata; recuperación broker y despliegue con4107 metadata idénticos, namespace/protegidos intactos, rollback09aded1,26GiB. HTTPS sintético3 pistas:463392bytes previews, plan real f15ff91/adapter3ddf34a, Companion real MP3 9s/5,3s/362578bytes, local-result200, reuse final sin DSP servidor ni originales transferidos, R2 SHA idéntico tras reopen, cierre/revocación PASS. Primer fixture save-mix409 corregido, QA cerrado. Sin cambios Companion/MAIN/FER/Core. Pendiente aceptación humana15 pistas y UI/browser completo, DNS; Golden general no aún. Ver JM_EFFECTIVE_SESSION_PUBLIC_20261209.md.

## 11/12 — P0 Mixer: niveles revisados y precisión VFR
Desktop Commander recuperado; verificado por IAP: portal 65d4b0d, broker 007d641, un worker activo gen44 (no cerrar fuera del canal Owner); VM 25GiB. Companion 0.6.16 intacto. Brave anterior: permiso 9,041s, Health200 primer clic; importación3 previews, detección y recuperación PASS según evidencia previa. Journal de la sesión sintética 060f2601cbc9: save-mix200, GET originals200, render202, tres POST originals200, sin local-plan; MP3 14s/562154 bytes. No es mezcla local certificada.
Candidato a49b2f1: el plan firmado por identidad de adaptador lleva base_gains del servidor; el adaptador los aplica con el mismo DSP, sin modificar el ejecutable Companion. El navegador verifica baseline exacto, Mixer/adaptador, y no cae a originales ante fallo de mezcla revisada. Referencias y PAN manual conservan ruta anterior. Nuevo adapter 8a6162f7a1a9282917992632f7fe3cac6642cf3d3bbb6e8d47fad6de6822a337. Mac: 7 Node, 5 Python firma, 1 HTTP DSP real aislado PASS; Linux: 1 firma +1 HTTP DSP aislado PASS. Tres pistas,9s,396900 muestras PCM estéreo a22050Hz, diferencia relativa0 en ambas plataformas. Firma incorrecta y baseline incorrecto409; recibo correcto200; sin rangos registrados en fixture de recibo. No es aceptación HTTPS/Brave ni mezcla sobre la sesión real recuperada. No activar perfil JM antes de release coordinada; no tocar MAIN/FER/Core.
Engine ab348e8: VFR real PTS inicial1,25s, intervalos33/67ms, inicio0,6/1,1s, master offset0,25s. 15 frames preview,30 export; ambos casos FAIL paridad de identidad p != e[::2]. No nueva corrección Engine, Golden general NO GO. Test reproducible y secuencias en evidence/20261211. Pendiente cierre seguro Owner, despliegue coordinado JM, prueba limpia Save Mixer→local-plan→Companion→local-result→render sin POST originals; no atribuir el fallo VFR a Mixer. Brave JS Apple Events desactivado; no se modificaron permisos.

## 11/12 — candidato íntegro preparado y VFR corregido
Engine candidato eb9411f8fdf0ad3f501c964a9d2a7a70a1e46573 (rama fix/jm-vfr-preview-cadence-20261211, base ab348e8): Stage plano VFR usa cadencia exacta de export y muestreo de frames pares para preview15fps; cache específica VFR, CFR/360 sin cambio. Mac34/34 PASS (2 VFR nuevos + regresión full-shot/retime plano/360); Linux2/2 VFR PASS. No desplegado. No certificar VFR general ni Golden global.
JM a49b2f1: primer preflight detectó inventario SHA heredado obsoleto en65d4b0d (4 diferencias conocidas) y007d641 (3). c54f506 íntegro, 0 discrepancias. Reconstruido bundle inmutable a49b2f1 desde c54f506 con cinco archivos exactos de Git y manifiesto, inventario íntegro, verificación de manifiesto y adapter PASS. Conserva wrapper worker c54f506 y Engine ab348e8. Perfil Mac nuevo 8a6162f7... preparado y verificado; asignación JM anterior intacta. Sin reinstalación Companion. Portal65d4b0d y broker007d641 activos sin modificación. VM activa, una reserva y un worker gen44. Página de cierre Owner autenticado abierta en Brave; accesibilidad remota no expone botón, captura de ventana falla, foco remoto no disponible. No se cambiaron permisos ni se forzó cierre. Activación y export público sin originales pendientes del cierre seguro por Owner. MAIN/FER/Core y proyectos intactos.
