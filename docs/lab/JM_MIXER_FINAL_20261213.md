# JM — último bloque Mixer / Full Session, 13-12-2026

Trabajo exclusivamente JM sobre `31b3a18` / documentación `343cbfd`. No se cambian Engine, renderer, Mixer, Companion, MAIN, FER, Core ni Golden References. Las pruebas utilizan la copia aislada existente de 13 canciones / 14 pistas. No se reimporta, redetecta ni vuelve a renderizar el concierto.

## Corrección del contexto de arranque

`DemoBroker.demo_start` recuperaba `config.last_project_path` antes de conocer la operación. Music recibía también aproximadamente 400 MiB del vídeo activo. Ahora la admisión sigue verificando Owner/catálogo/ledger y arranca el Engine sin abrir ese vídeo. Una variable de entorno fija del broker JM/R2 controla ese comportamiento; no procede del navegador.

La petición autenticada determina los medios. Music recupera sus referencias registradas; uploads no hidratan el vídeo. Stage recupera su proyecto mediante el canal Owner y reutiliza `POST wizard/projects/open`; el primer `GET wizard/status` sin selector restaura el proyecto después de hidratarlo. Una consulta tardía con `project_id` nunca cambia el proyecto activo. Se mantienen generación, FD/UID, CSRF, namespace, symlinks, hashes, bloqueo Owner, PrivateNetwork y DynamicUser. El worker no recibe cliente ni credenciales S3.

El arranque frío tampoco debe borrar `personal_logo_path` porque el logo esté archivado: conserva la configuración existente y las operaciones explícitas de Branding mantienen su comportamiento. La configuración se contrastó con el respaldo y quedó idéntica.

## Recuperación y memoria

- Verificación de archivado: lectura completa, tamaño y SHA-256, con buffer de 1 MiB, sin crear una segunda copia temporal del objeto remoto. El cierre sólo retira el archivo local después de esa verificación.
- Una única validación completa del catálogo bajo el bloqueo de recuperación. La admisión y las demás operaciones conservan la validación normal; no se cachean comprobaciones de symlinks ni se omiten recibos ajenos.
- Lotes solicitados de hasta 128 MiB: máximo cuatro lecturas; lotes mayores: máximo dos. Son los archivos necesarios de la operación actual, sin prefetch de otras canciones. Se conservan las dos plazas globales de operaciones R2 y la capacidad reservada al control/cierre.
- El plan automático válido se reutiliza; no se repite análisis. Las preescuchas actuales se recuperan en un lote y se evita repetir su animación de análisis. Los controles quedan habilitados con sus valores reales.
- No se amplía MemoryMax (512 MiB), CPUQuota (200 %) ni TasksMax (128).

## Mediciones reales

Runtime público **6f94ea8**, API Engine **ab348e8**, renderer **2b02cab**, Mixer **f15ff91**, Companion **0.6.16** / adaptador **ad9169f73dca…**. Brave 158.1.100.59, macOS 26.7.1 x86_64. Sesión Google real existente; no nuevo intercambio OAuth. Se usó solamente la pestaña Montara existente; no se abrieron ni operaron otras ventanas.

Frío significa preescuchas audiovisuales retiradas de la VM y recuperación R2, con análisis/Opus persistidos válidos. No equivale al primer análisis de una canción nueva ni al vaciado global de caché del sistema.

| Operación | Referencia 31b3a18 | Final 6f94ea8 |
|---|---:|---:|
| Mixer frío completo | 16.240 ms | **9.239,4 ms**, n=1 |
| POST mix HTTPS | 4.995,6 ms | 3.167,6 ms |
| Mixer cacheado | 244,9 ms, n=1 | **264,2 ms mediana**, n=6 |
| Peticiones apertura | 15 | 15: 1 POST +14 pistas, 0 errores |
| Preescuchas al Mac | 10.483.500 B | 10.483.500 B /14 decodificadas |
| Análisis válido reutilizado | 0 ms | 0 ms; hash PCM331,2 ms |
| Primera reacción de apertura | 37,4 ms | 28,7 ms |
| Save Mix / Apply All | 0,82 /0,90 s | PASS anterior conservado; no repetido |
| Feedback render | 58,3 ms | PASS anterior conservado; no nuevo render |

La mejora fría observada es **43,1 %**. Son muestras individuales por versión, no p95 ni garantía para todo hardware/red. Los intermedios también se registran: 18,92 s en69953f0, 13,07 s en7bfe751 y 13,22 s enaebe1f6. El primero tuvo lecturas AX durante la carga; las últimas mediciones se dejaron terminar sin capturas intermedias.

Caché: **606,9; 248,2; 228,4; 260,8; 313,9; 267,6 ms**. Cero HTTP en las cinco repeticiones, ajustes idénticos. La primera excedió500 ms (605,5 ms dentro de la función;606,9 ms incluyendo el wrapper). La mediana cumple; **no se certifica que todas las reaperturas estén por debajo de500 ms**. Se conserva ese pico como observación de latencia, sin ocultarlo ni ampliar recursos.

### Localización de las esperas

El POST final declara Owner2.488,7 ms /broker12,1 ms /Engine351,5 ms; de estos últimos,331,2 ms corresponden al hash, no a repetir el análisis. Se recuperan sólo los14 PCM acotados (100.664.900 B) y sus14 Opus (10.483.500 B). El vídeo activo no se recupera. Branding y el resultado anterior que muestra la página son recursos separados de interfaz, no grabaciones de vídeo.

Último cuerpo de pista:7.901,8 ms desde el clic. Dos decodificaciones simultáneas como máximo,792,4 ms máximo por llamada; período de decodificación solapado con red3.712,6 ms. Las14 pistas y los ajustes están listos antes de finalizar el cronómetro.

Una comparación real con los mismos14 Opus dio **2.816,1 ms con2 llamadas frente a3.583,5 ms con14**. SHA-256 del PCM de **todos los canales**, sample rate y longitudes idénticos. Se limita sólo el codec; las descargas siguen concurrentes y el retry WAV existente se conserva. Se evita además reconstruir de nuevo los strips cuando no hubo animación del análisis cacheado.

### Stage frío y persistencia

Prueba técnica por la URL HTTPS pública con Owner sintético existente, Engine real y R2: admisión3.243,5 ms, recuperación/status3.385,2 ms, GET project135,1 ms. Dos cámaras recuperadas con SHA idéntico,15 tomas y JSON/plan intactos; cierre confirmado y sesión temporal revocada. No se presenta como un nuevo E2E visual Stage ni repite importación/sincronización/render.

La aceptación final de Music usa la cuenta real autenticada en Brave y su copia aislada. Original, copia y configuración idénticos al respaldo; resultado MP3 existente de3.302.921 B conserva su SHA anterior. No se cambia DSP, panorama, sonido ni el resultado nativo acreditado.

### Recursos y dimensionamiento

Broker: **memory.peak179,84 MiB**, muestra fría máxima176,59 MiB: anónima65,01 /archivo106,5 /kernel3,76 MiB. Máxima anónima del ciclo68,11 MiB; tras cerrar,69,82 MiB de memoria total. **0 eventos max y0 OOM**. Worker: memory.peak114,64 MiB; CPU muestreada35,3 %. BrokerCPU103,25 %,10 tareas; límites512MiB/200%/128 intactos.

Es evidencia de presión por recuperación/caché audiovisual evitable, sin crecimiento de heap hacia512MiB en el recorrido corregido. El pico antiguo no tenía desglose file/anon; no se inventa retrospectivamente. Se mantiene512MiB: no hay evidencia para aumentarlo. No se extrapola un número nuevo de usuarios a partir de un solo Owner; las plazas de admisión existentes no cambian.

Durante la ventana fría, IO de bloque del broker: lectura0 B /escritura111.214.592 B; las lecturas lógicas pueden estar en page cache. No equivale al tráfico total de red. Brave agregado (incluye otras ventanas del usuario): CPU máxima248,6 % /RSS4.631,7 MiB; no se atribuye todo ese consumo al Mixer. Companion permaneció ocioso, health200 y pins correctos; se conserva la certificación previa de mezcla nativa sin repetirla.

Cierre final por Owner: generación64 stopped, cgroup ausente,0reservas/medios gestionados locales/descargas R2 pendientes. Resume latest devuelto al original. Disco15,24GiB libre. La comprobación HTTPS pública final devuelve200.

[Datos numéricos saneados](evidence/20261213/jm-mixer-final-20261213.json). Logs completos, inventarios y backups quedan privados.

## Incidencias del ensayo, no ocultadas

El primer driver Music utilizó tipos guardados diferentes de los que emitía la interfaz y obtuvo un cache miss legítimo (HTTP202); se corrigió el driver usando los tipos reales del navegador y contrastando la clave, sin forzar un hit en producto. El primer arranque del test JS Linux no tenía su fixture `full-session.js`; se completó esa copia y se ejecutó la suite final. Una primera sonda DevTools tenía un error de sintaxis y se corrigió antes de medir. No se eliminaron tests, ampliaron timeouts ni ocultaron estas incidencias mediante mocks de aceptación.

## Pruebas focalizadas

71 pruebas Python y 9 subpruebas PASS en Mac y Linux:

```sh
python -m pytest -q tests/test_native_owner_supervised_launch.py tests/test_r2_draft_gateway.py tests/test_r2_workspace_lifecycle.py tests/test_r2_owner_ipc.py tests/test_jm_lazy_branding.py
```

18 pruebas JavaScript PASS en Mac y Linux, incluyendo presupuesto de codec, caché y fallback WAV. La comparación PCM del codec es real en Mac, no una simulación de WebAudio en Node.

```sh
node --test tests/mixer-decode-budget.test.cjs tests/mixer-cold-reuse.test.cjs tests/jm-local-mixer-compatibility.test.cjs tests/full-session-resume-readiness.test.cjs
```

Incluyen validación del catálogo dentro del lock, rechazo de catálogo ajeno antes de R2, readback corrupto que conserva el archivo local, concurrencia acotada, restauración Stage, consulta tardía, Music sin vídeo y controles cacheados. No es una nueva certificación global `e2e_journey` ni aceptación humana.

## Activación y recuperación

Commits de producto: `408cc11`, `69953f0`, `7bfe751`, `aebe1f6`, `6f94ea8`. Bundles inmutables de 3.091 entradas, inventario leído y verificado como usuario sin privilegios antes de activar. Backups consistentes de cinco SQLite, tres configuraciones JM y metadatos críticos. Las activaciones comprobaron cero reservas antes de cambiar coordinadamente portal/broker; salud HTTP200. No se modificaron bundles publicados.

Rollback compatible R2: `31b3a18`, cuyo inventario se verificó antes de construir. Guardar/cerrar por Owner, esperar ledger stopped/PID0/cgroup vacío; restaurar únicamente las configuraciones JM de ese respaldo; daemon-reload y arrancar sólo broker/portal JM; comprobar pins y salud HTTPS. No restaurar SQLite antiguas ni borrar/recrear objetos R2. Las nuevas cachés conservan los formatos previos. El procedimiento está preparado; no se presenta como un rollback nuevo ejecutado en esta intervención.

Durante una pausa se encontró la VM detenida; se inició la misma instancia con la autorización vigente. No se cambió su política de apagado ni infraestructura.

## Referencia y continuación

Se conserva esta combinación como **referencia funcional acotada Mixer/Full Session**: objetivo frío <10s acreditado, mediana de caché <500ms y pico inicial607ms explícitamente registrado. No se modifica el catálogo Golden ni se proclama un SLA o la certificación global de Montara.

No se mezclan cambios de Engine con este bloque. Se retomó el runbook [precisión/exportación](JM_D_PRECISION_CERTIFICATION_20261208.md): siguiente gate, comprobar ancestralidad y validación Linux del retime plano documentado, después contratos360, VFR/offsets y velocidades. No repetir CFR30 ya certificado ni declarar esas pruebas avanzadas PASS sin ejecutarlas. La cola de preparación de otras canciones sigue desactivada.

La consulta remota de comparación `cd7bc764…ab348e8` devolvió HTTP404. No permite deducir ancestralidad; recuperar/verificar la referencia de esa fase antes del gate Linux. Ninguna prueba avanzada de precisión se declara ejecutada por este sondeo.
