# Sincronización automática de cámara silenciosa — 17/12/2026

Petición: eliminar la obligación de buscar segundos o confirmar un evento común para poder montar. Se mantiene la corrección manual opcional en Avanzado.

## Implementación

Engine `6cafc9889556a939462f67f146abe162aa258670`; portal `c7bd17b2faaa577f30ef7fe9c059dbb77b8b1bfc`.

El motor comprueba primero timecode y hora de grabación. Las propuestas deben verificarse visualmente. Si los relojes faltan o son inválidos, correlaciona descriptores de energía de movimiento normalizados por imagen; busca una coincidencia global única y verifica ventanas cortas separadas a 25 fps. Exige tres verificaciones fuertes y distribución temporal suficiente; una cuarta ventana compatible puede ampliar la cobertura. Las escenas estáticas y señales periódicas ambiguas no producen una sincronización inventada. Otra cámara fiable puede corroborar el resultado.

La recuperación se ejecuta en un trabajo por proyecto/página con lock y cancelación cooperativa; sólo procesa cámaras pendientes y reutiliza características con firma de archivo. La web la inicia al restaurar Footage pendiente. No exige seleccionar un tipo de cámara ni introducir tiempos para ejecutar la recuperación. El formulario manual queda cerrado en Avanzado. Automatic conserva los roles de cámaras fijas detectados previamente.

## Evidencia real

Toma silenciosa MAH03089, 820,8 s. Reloj inválido. Se usaron exclusivamente los proxies existentes; el disco de originales no estaba conectado.

| Verificación | Resultado |
| --- | --- |
| Coincidencia global frente a cámara con audio | Correlación 0,604916; margen 0,378880 |
| Ventanas automáticas | 258 /366 /525 /693 s |
| Desfases relativos | −74,68 /−74,64 /−74,64 /−74,68 s |
| Correlaciones de las ventanas | 0,456740 /0,831420 /0,892365 /0,885078 |
| Offset final contra máster | −0,8205442176870719 s |
| Corroboración con segunda cámara | Correlación 0,804400; diferencia 0,04 s |
| Selección normal para Cut | Tres cámaras, cero exclusiones |
| Persistencia | Brave muestra «Synced automatically», también tras recargar |
| Edición guardada | SHA de ambos edit_plan.json idéntico antes/después |

La ejecución real desde Brave comenzó aproximadamente a las 09:23:25 UTC y finalizó a las 09:25:53 UTC, con caché del propietario inicialmente sin estos perfiles. La fase de diagnóstico previa usó otra caché; no se copiaron offsets ni pruebas al proyecto. La identidad manual permanece false, la confianza original del audio se conserva como 0, y la autorización de uso procede de la prueba visual registrada. Dispersión de 0,04 s entre ventanas y muestreo de 0,04 s no garantizan ese error absoluto en cualquier grabación.

## Validación y despliegue

186 pruebas Engine, 20 Montara con 24 subpruebas y 8 pruebas JS dirigidas pasaron. Se incluyen rechazo de señales sin evidencia, prioridad del reloj, consenso con outliers, aislamiento de proyecto/página, bloqueo de operaciones concurrentes, conservación de planes y roles automáticos. Core nativo y receta son idénticos al renderer aprobado `f79750d9836ab11874047361b720901620ff2dc2`.

Bundles inmutables. Activación exclusiva LAB-JM con worker idle cerrado por el control verificado del broker, copia consistente del ledger y configuraciones. Los hashes de proyecto/sync/plan no cambiaron durante activación; el trabajo normal posterior actualizó sync y marcó Cut/Edit stale sin sustituir los planes guardados. Copia privada de rollback de configuración `montara-jmlab-auto-sync-20261217T092247Z`; no restaurar el ledger sobre trabajos nuevos.

Los proxies permanecen utilizables sin disco. No se ha generado un nuevo montaje ni MP4 final en esta entrega; la aceptación con originales sigue pendiente del disco. No se modificaron MAIN, FER, Companion ni mezcla DSP.
