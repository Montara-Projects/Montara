# LAB-JM — incidencia 02: eliminación independiente de recuperación R2

04/12/2026. Base desplegada **b3cfa736c709fa913aa10a17f46500fd8e2352d9**, candidato **530d12ccc0c4c34e3e7e2aa7f5659b975a815a50**. Engine API83e7088, Mixerf15ff91 y rendererJM5e8e4f3, sin cambios de pines. Sin cambios de interfaz, Companion, MAIN, FER o Core.

## Causa y alcance

El gateway ejecutaba la hidratación de `@active` y de referencias del cuerpo antes de reenviar cualquier petición. El gate interno podía repetirla. Una eliminación acababa así intentando recuperar fuentes ausentes del proyecto seleccionado o de otros proyectos, o leyendo un `edit_plan.json` histórico mayor de8MiB. El resultado era503/phase=hydrate antes de que se ejecutase el handler de borrado.

Se separa exclusivamente la retirada de proyectos de la recuperación audiovisual. Se conservan los límites y validaciones de recuperación/lectura/render; no se aumenta el límite de8MiB ni se habilitan rutas genéricas. Un proyecto sigue necesitando metadata de identidad válida, sin enlaces y dentro de su Owner.

El informe adicional del usuario no era `/health`: era GET de estado de Full Session con503. La sesión había finalizado la detección y conservaba **14 pistas /24 canciones**. Se aplica la misma separación a **GET exacto `/montara/session/<12hex>`**, que sólo consulta metadatos: no inicia procesamiento, mezcla ni recuperación de medios. Los demás endpoints de Session conservan sus validaciones normales.

## Implementación

- `native_owner_web_gateway`: no hidrata para delete Audio/Video. Mantiene autenticación, CSRF, generación y validación de referencias Owner. Antes de borrar consulta el estado real del worker y rechaza actividad. Tras éxito comprueba la identidad que devolvió el handler y confirma la retirada en el catálogo R2; un fallo posterior se comunica expresamente, sin fingir éxito cloud.
- `native_owner_workspace_gate`: mantiene la validación de proyecto y adquiere el `.pipeline.lock` existente de Engine para la eliminación Video; un pipeline ocupado devuelve409. No lee el plan de edición ni recupera grabaciones para eliminar.
- Se reutilizan **los handlers originales**: Video se mueve a la papelera recuperable existente y conserva la elección de exportaciones; Audio elimina sólo el registro, con su revisión y confirmación `keep_exports`. No se purgan originales, exportaciones ni objetos R2.
- El canal Owner existente admite la operación interna acotada `retire-project`; broker repite la validación de sesión/workspace/generación y exige que el registro ya no exista. No se concede una operación de borrado S3 al navegador o al worker.
- El catálogo privado existente conserva los recibos de proyectos retirados fuera del conjunto activo, incluyendo versiones distintas de un mismo nombre. No se borra ningún objeto remoto. Sin recibos activos del proyecto retirado, una hidratación posterior no recrea sus medios/carpetas ni el proyecto. Originales compartidos bajo Uploads permanecen activos.
- `Exports`, carpeta ya utilizada por el handler original, se incorpora al ciclo R2 para conservar las exportaciones locales que el usuario decide separar. Los recibos de exportaciones frías se retienen con el proyecto retirado. No se desarrolla otra papelera, interfaz, base de datos o servicio.

## Pruebas

**86 tests PASS /34 subtests PASS**, Linux/Python3.11, dependencias existentes. Incluye handlers reales Montara/Engine en directorios desechables, gate autenticado, revisión Audio, pipeline ocupado, CSRF, Owner, fuentes ausentes, plan mayor de8MiB, archivo de nube fallido, persistencia del catálogo retirado, protección de originales/exportaciones y reutilización de nombres. También regresiones del guardado Mixer b3cfa73 y proof G14. Sin renders ni importaciones de usuario.

Las pruebas unitarias con transporte S3 simulado no se presentan como Cloudflare real. La aceptación del runtime público utiliza los handlers reales, el gateway HTTPS, el broker Owner y Cloudflare R2; ningún render ni sincronización. Generación34: eliminación Video200 pese a fuente inexistente y plan de9MiB; eliminación Audio200 pese a fuente ausente sin R2. Actualización de ambos catálogos PASS. Exportación local trasladada al estante y archivada, exportación fría conservada en recibos retirados, original Uploads intacto. **2.847 JSON preexistentes byteidénticos**, sin recrear ningún proyecto de usuario. El catálogo de Audio preexistente estaba vacío: no se presupone que siga existiendo un ID de otra intervención ni se restaura contra la voluntad del usuario.

**Cierre34 y reapertura35 PASS:** broker confirmó el cierre y la retirada física de medios desechables locales. Tras arrancar otro worker, ambos catálogos siguen sin los proyectos retirados. Una petición real de hidratación del antiguo directorio no lo recrea. Se recuperan por R2 el original y la exportación separada, con los mismos SHA; el recibo de la exportación fría sigue protegido en el catálogo retirado. Los2.847 JSON preexistentes siguen idénticos.

Tiempos del fixture por HTTPS: deleteVideo **2,113s**, deleteAudio **0,611s**, consulta Session **0,069s**. No son benchmarks de proyectos grandes. Sin prueba visual nueva de Brave: el control de esa URL no estaba disponible; no se presenta API como aceptación humana.

| Comprobación pública real | Resultado |
|---|---|
| Borrado Video con fuente ausente y plan9MiB | PASS200 |
| Borrado Audio con fuente ausente y sin reciboR2 | PASS200 |
| Actualización de ambos catálogos | PASS |
| Cierre34 confirmado y medios de prueba ausentes | PASS |
| Reapertura35 sin resurrección desdeR2 | PASS |
| Original y exportación recuperados con SHA iguales | PASS |
| Conservación de metadata preexistente | PASS2.847 JSON |
| Consulta de la sesión existente | PASS200/14 pistas/24 canciones |
| Verificación visual en Brave | Pendiente, no ejecutada |

Runtime final530d12c/EngineAPI83e7088/Mixerf15ff91; worker35 con DynamicUser/PrivateNetwork. Broker512MiB/CPU200%/Tasks128 conservado. Rollback compatible verificado contra el catálogo real nuevo, no sólo un fixture. **31,58GiB libres**.

El bundle nuevo es inmutable; web/app.py/audio_project_store/Engine/Mixer/proof coinciden con b3cfa73 y G14 en sus partes correspondientes. Copias consistentes de SQLite/configuración y metadatos antes de activar; cierre Owner33 confirmado por broker con checkpoint R2. La detección de audio estaba en `review`, no se interrumpió.

## Transferencias reportadas y rendimiento

Los registros recientes revisados en el servidor son **Opus con `compact_preview=true`**, aproximadamente23–49MB: son versiones pequeñas, no los WAV completos. Todas las completadas revisadas estaban catalogadas en R2; una que aún estaba incompleta no se presentó como archivada. Posteriormente no quedaban subidas recientes incompletas.

El diagnóstico de consola `source: other` no distingue audio original, copia sin pérdidas y Opus: por sí solo no permite afirmar que se subieran originales. `file_mib` y `transferred_mib` miden el archivo entregado al uploader (aquí el Opus), no el original del Mac.

Las muestras aportadas por el usuario miden setup165–173s, upload75–96s y finalize21–26s, total275–286s,0,27–0,33MiB/s. **Rendimiento insuficiente incluso usando preescuchas pequeñas.** Las causas por fase requieren medición focal posterior; no se atribuye todo a ancho de banda ni se optimiza durante el arreglo de borrado.

Verificación adicional real: un WAV original **sintético de1.644bytes** recorrió init→PUT→finish mediante HTTPS de Montara y quedó en R2 con SHA/tamaño correctos. No se subió ningún nuevo original real del usuario. Se cruzaron exactamente las14 subidas Opus de la sesión existente con su catálogo R2: **382.804.808bytes**,14/14 con recibos. No es una prueba de rendimiento de originales grandes ni de vídeo original.

Ambos modos usan el uploader y archivado R2 existentes; nunca deben confirmarse como durables sólo por existir en VM. La rama original de vídeo requiere consentimiento explícito. El selector general por importación entre original y versión pequeña queda como requisito posterior: **no está implementado como nuevo diálogo en esta intervención**, porque el usuario ha restringido los cambios de interfaz. No se cambia silenciosamente su elección ni se suben nuevos originales reales durante estas pruebas.

## Avisos `/health`

Companion JM responde localmente **HTTP200 /0.6.16 /Engine5e8e4f3**, con origen CORS exacto de LAB-JM; OPTIONS de red privada devuelve204 y `Access-Control-Allow-Private-Network: true`; no se reinicia ni reinstala. La lista «Blocked» carece de Request URL/motivo de bloqueo y no prueba por sí sola un fallo de servicio. El usuario facilitó después un503 de Session, tratado arriba, no una petición de salud. Escribir `/health` solo en la consola produce un error de sintaxis JavaScript y no comprueba la salud. La causa concreta de los bloqueos del navegador sigue sin verificarse; no se modifican permisos ni CORS indiscriminadamente y no se declara PASS visual.

## Rollback

Se conserva b3cfa73 y la referencia G14 original. **No volver al bundle b3cfa73 puro si ya hay recibos activos bajo Exports**, pues su guard de raíces no conoce esa carpeta. Se preparó además un bundle inmutable de rollback con portal/guardado Mixer b3cfa73 y exclusivamente el adaptador R2 de530d12c compatible con Exports y recibos retirados; inventario y manifiesto verificados. No se deshace el catálogo actual ni se restauran bases antiguas sobre guardados posteriores. Antes de revertir: cierre Owner reconocido y checkpoint, cambiar sólo punteros JM al rollback compatible, mantener Engine83/Mixerf15/R2 y comprobar reapertura. La reversión no resucita proyectos retirados ni elimina objetos.

Durante la preparación del despliegue, el driver intentó respaldar un antiguo ID de audio que ya no existía. Se corrigió el driver para respaldar el catálogo Audio actual, sin recrear el proyecto ausente; se completó la activación con respaldo consistente y guardas de reversión. No se atribuye esa ausencia a este arreglo.

## Incidencias de los drivers

Además de la referencia de backup antigua, se corrigieron supuestos del driver de aceptación: el estado público de Session expone `track_files`, no `tracks`; las operaciones Owner deben usar el socket Owner con la identidad web autorizada, no el listener root del broker; el cruce de Opus debe limitarse a las14 referencias reales de la sesión, no afirmar que todas las preescuchas históricas del servidor tienen R2. Ninguna de estas correcciones relajó comprobaciones ni cambió datos reales. Los rechazos de socket permanecieron activos; se reutilizaron los mismos fixtures tras esos errores, sin crear proyectos alternativos para ocultarlos.
