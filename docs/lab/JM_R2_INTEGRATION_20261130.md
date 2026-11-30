# LAB-JM R2 — 30/11/2026, intervención de 20 minutos

## Estado real
**Transporte real validado; integración completa de almacenamiento en JM NO terminada ni activada.** Runtime público conserva Montara 99db0ed, Engine e8d50a4 y Mixer f15ff91. Rama `feat/jm-r2-private-media-20261130`, base documental 327499a. Sin MAIN/FER/Companion, reinicios, nuevos buckets o recursos cloud.

## Configuración y privacidad
- Bucket existente `montara-media-weur-pilot`, cuenta del propietario comprobada por API. Location WEUR, jurisdiction **default**, no EU restringida. El propietario autorizó expresamente probar grabaciones reales en el bucket actual.
- Creado token Account exclusivo JM, Object Read & Write limitado a ese bucket. Panel confirmó alcance y prueba S3 rechazó otro bucket (403). Tokens anteriores intactos.
- Credenciales S3 guardadas fuera del repositorio, en archivos privados 0600 y directorios 0700 del Mac y usuario JM de la VM. Se trasladaron por IAP/SSH cifrado. La captura de credenciales se cifró antes de salir del control de navegador; ningún secreto se imprimió o publicó.
- El conector Cloudflare carece de scopes de creación de tokens; se utilizó el panel con confirmación del propietario.

## Implementación
Reutilizado `urano/r2_private_s3.py` histórico de #324/#325 y PR #403, sin fusionar su rama completa ni activar D1/grants.
- Archivo grande: lectura acotada, multipart de 16 MiB, journal privado atómico y bloqueo, cotejo de partes remotas/ETags y SHA de partes para reanudar sin duplicarlas.
- Hash completo del original y metadatos de tamaño/SHA; reconciliación si Complete terminó pero se perdió la respuesta; fuentes cambiadas se rechazan.
- Descarga con SHA/tamaño verificados, publicación sin sobrescribir y retirada de .partial incluso ante error.
- Contexto de procesamiento con scratch privado retirado al salir correctamente o por excepción; cancelación explícita aborta solo el multipart incompleto propio.
- Factory distingue endpoints default/EU; no convierte WEUR en EU por nombre.
- Hook opt-in en el manejador existente `/montara/uploads/.../finish`: persiste el archivo en R2 antes de publicar la clasificación. Credenciales/scope solo de configuración de worker, nunca JSON del navegador. Configuración ausente o desconocida falla cerrada; un fallo de R2 no se anuncia como carga completa ni éxito local. Conserva bytes para reintento explícito.

**El hook solo se habilitó en apps de aceptación aisladas. No está configurado en el bootstrap del servicio público.** Su scope piloto de tres tenants requiere un mapa privado aprobado de identidad Owner antes de uso multiusuario real; no se infiere por correo ni por datos del navegador.

## Evidencia real
| Prueba | Resultado |
|---|---|
| Mac: Montara resumable init/PUT/finish → S3 privado → recuperación | PASS, archivo real 1.065.774 bytes de AMEHC |
| INSV real multipart | PASS, 90.362.209 bytes, interrupción tras primera parte y reanudación |
| Descarga SHA-256 completa del INSV | PASS, `ec592c519950727b7dfb31cca57d3d41e07a59b23dee6af269330dd2244f05e2` |
| Archivo pequeño SHA-256 | `e2fb1bdbd85927f8c449ea6f4fc95868661e6cfd95e417c0e62f0f5e7fff35a6` |
| Originales rehasheados al terminar | PASS, sin modificación ni traslado |
| Scratch tras excepción y tras uso normal | PASS |
| Cancelación multipart real y reintento de cancelación | PASS; NoSuchUpload después de abortar |
| Objetos de prueba y acceso a otro bucket | Objetos eliminados; otro bucket 403 |
| Linux: Owner/CSRF → socket privado → mismo upload handler → R2 | PASS con identidades sintéticas del harness existente, no nuevo Google Login |
| Segunda identidad / CSRF ausente | 404 / 403, respectivamente |
| Recuperación fría y metadatos de tiempo/streams | SHA y ffprobe idénticos; no equivale a un nuevo E2E de sincronización Stage |
| Mac regresión resumable + transporte | 28 PASS; dependencias instaladas solo en entorno temporal de QA |
| Linux transporte candidato | 10 PASS, repetidos con el ajuste de estado incomplete |

Primer intento de pruebas de audio en Mac: 2 fallos por faltar NumPy/soundfile en entorno nuevo, resueltos instalándolos allí y repitiendo suite. Primer Owner en Mac no es ejecutable fielmente por SO_PEERCRED Linux; se repitió satisfactoriamente en VM sin cambiar la seguridad para emularlo.

No se han procesado 455 vídeos ni transferido 38 GB. INSV se valida como transporte opaco: Stage sigue exigiendo 360 cosido MP4, sin habilitar formatos no soportados.

## Almacenamiento y conservación
VM: aproximadamente 43 GiB libres al inicio, **42.54 GiB** finales (56%); no limpieza de datos existentes. Fuentes de AMEHC intactas. Temporales de aceptación se retiraron solo en sus directorios privados; informes/journals/código pequeños se conservan. Credenciales permanecen protegidas. Portal y broker JM siguen activos sin reinicios.

## Pendiente antes de activar R2 en público
1. Conectar la identidad Owner real al scope privado y entregar credenciales al worker DynamicUser mediante mecanismo seguro existente; no volver legible el secreto globalmente.
2. Resolver referencias de Uploads/proyectos a objetos R2 y materializar solo los medios requeridos **antes** de las guardas de existencia/path del Workspace Gate y Engine. Hoy esos contratos exigen archivos locales.
3. Integrar resultados de Music/Mixer/Stage/Push, manifests, exportaciones y descargas privadas con el mismo catálogo; no solo originales subidos.
4. Acotar el scratch a toda la vida del trabajo asincrónico y descargas. Tras cierre/cancelación/error, comprobar locks/referencias, integridad R2 y recuperación antes de retirar caches locales. **No usar after_request para borrar archivos de renders que siguen en marcha.**
5. Reapertura real de proyecto desde R2, edición/sync, exportación y descarga autenticadas; negativos entre dos propietarios; recuperar tras reinicio. Solo entonces habilitar modo R2 en JM y limpieza de cachés. Los captions/ediciones/metadatos no son objetivos de limpieza.

No se activó borrado automático de caches existentes: hacerlo ahora rompería fuentes que Workspace Gate/Engine todavía resuelven en disco. Tampoco se declara que JM ya haya dejado de usar almacenamiento VM. El siguiente bloque es implementación del ciclo de vida, no otra auditoría general ni crear más tokens.

## Reproducibilidad y rollback
Tests focales: `python -m pytest -q tests/test_r2_file_transport.py tests/test_resumable_upload.py`.
Prueba real explícita: `tests/e2e_jm_r2_transfer.py --credentials <archivo privado> --small <medio autorizado> --multipart <INSV autorizado> --output <directorio nuevo>`. Requiere boto3/Flask y bucket piloto; no imprimir configuración. Un fallo conserva journal privado para recuperación/abort explícito.
Informes privados: report.json y owner-report.json, logs y journal del piloto; no copiar secretos ni rutas de medios al issue público. Script Owner Linux usa el harness existente y binario del Engine fijado.
Rollback actual: no hace falta revertir servicios, porque no hubo despliegue. Dejar el candidato sin habilitar conserva 99db0ed. La retirada futura del token requiere confirmar que no hay transferencias activas y revocarlo por su nombre; nunca tocar tokens de otros servicios.
