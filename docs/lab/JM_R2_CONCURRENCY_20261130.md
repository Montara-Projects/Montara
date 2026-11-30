# Concurrencia real R2 — LAB-JM, 30/11/2026

Base **6535009**, rama `feat/jm-r2-private-media-20261130`. **PASS del escenario medido: una transferencia R2 + operaciones de otro Owner**. Aceptación aislada, no despliegue público ni prueba de capacidad máxima multiusuario.

## Método reproducible
- Vídeo TuneUp autorizado completo: **148.195.805 bytes**, SHA `f85dc3b73e4cbd226e989f699fff411c69fb2f9e50c53fb8ad628ab218806e2f`. Copia SSH cifrada al host; original Mac rehasheado intacto, copias temporales de entrada Mac/VM retiradas después.
- Broker host con adaptador R2 y credencial existentes; workers reales Montara con **PrivateNetwork=yes / DynamicUser=yes**, Engine e8d50a4, Mixer f15ff91 y aplicación 99db0ed. Dos identidades SessionStore y workspaces independientes; cliente web ejecutado sin privilegios y sin memoria/credenciales S3 heredadas.
- `media_owner archive` autentica Owner/CSRF/workspace/generación y valida el worker antes de archivar el vídeo. **9 partes reales**, sin sleeps, retardo artificial, servidor S3 falso ni alteración de cuerpos/respuestas.
- Observador sólo registra inicio/fin de cada upload_part real. Se comparan esos intervalos con los de las operaciones del Owner B; no se considera que un Future pendiente demuestre transferencia.
- B alterna status_owner autenticado y HTTP `/montara/version` de su propio editor mediante descriptor autorizado. **Las 16 operaciones se solapan con peticiones S3 reales**; la muestra se concentra al principio de la transferencia, no certifica todos sus instantes.
- Se reutilizó el loop de admisión existente extrayéndolo a `serve_broker_connections`: mismos 4 ejecutores / 8 admisiones y mismo dispatcher. Función compartida entre producción y aceptación, no un pool simulado. No servicio/capa nueva.

## Medidas observadas

| Medida | Resultado |
|---|---:|
| Tamaño de archivo | 148.195.805 bytes / 141,33 MiB |
| Ventana multipart, incluyendo separación entre partes | 11,77 MiB/s |
| Fase cliente de archivo+verificación+operaciones/cola | 19,52 s / 7,24 MiB/s |
| Operaciones B solapadas | 16 |
| Latencia B mínima / mediana / máxima | 11,59 / 13,67 / 17,87 ms |
| CPU del broker en la fase cliente | 3,55 s CPU |
| CPU broker media de campaña, respecto a un núcleo | 16,93 % |
| CPU ocupada VM media de campaña | 3,70 % |
| RSS máximo del broker de aceptación | 104,28 MiB |
| Memoria disponible mínima de VM | 29,86 GiB |
| Crecimiento temporal observado en filesystem VM | 282,77 MiB |
| Espacio libre al terminar | 43 GiB, redondeado |

Las velocidades son de ventanas distintas: multipart frente al recorrido de archivo/readback y comprobaciones. Las medidas de campaña incluyen arranque de workers, reanudación/cancelación y verificación; CPU/disco del sistema también pueden incluir actividad ajena. No se atribuye todo el consumo global al proceso de transferencia.

## Cola, límites e aislamiento
- Se admitieron **8 conexiones** (4 ejecutando y hasta 4 esperando); la **novena fue rechazada**, sin crecimiento de cola ilimitado. Para comprobar el límite se usaron frames incompletos, no transferencias S3 falsas. Tras liberar esas conexiones, status_owner volvió en **14,43 ms**.
- Métricas del listener: admitidas 29, rechazadas 1, pico 8, pendientes 0 al terminar.
- Tres rechazos comprobados: Owner B sobre workspace A, generación obsoleta de A y referencia a un archivo de A desde el workspace propio de B. No se mezclaron namespaces de medios/proyectos ni permisos. El ValueError normalizado del log corresponde al intento negativo esperado, no a fallo del archivo autorizado.
- La unidad pública actual informa **MemoryMax=infinity / TasksMax=35470**; no se cambiaron configuraciones. El acotado 4/8 pertenece al listener, no es una cuota RAM de systemd.

## Interrupción, recuperación y limpieza
1. Después de subir y registrar una primera parte **real**, se provoca una interrupción local antes de la segunda petición. No se fabrica una respuesta S3.
2. Reanudar usa el journal existente y ListParts/ETag reales; **omite la primera parte ya validada**, envía las 8 restantes y verifica el archivo íntegro descargado mediante SHA. Temporal de procesamiento eliminado.
3. Otra subida se interrumpe igual y se cancela con **AbortMultipartUpload real**. ListParts confirma **NoSuchUpload**. Journals y locks de estos casos retirados.
4. Cierre de ambos Owners mediante broker, cgroup vacío y checkpoint verificado: copia audiovisual del workspace retirada. Objetos remotos sólo propios de QA y copias de entrada también retirados. Evidencias/journals de resultado conservados como metadatos privados.

Cancelación verificada en el adaptador sobre un multipart interrumpido; **no se probó ni añadió un botón de cancelación UI o una nueva orden IPC para abortar un archive activo**.

## Código, evidencia y límites
- `tests/e2e_r2_concurrency_linux.py` y `tests/r2_concurrency_client.py`: benchmark root + cliente sin privilegios reutilizando el harness y worker reales existentes; `--code --bundle --engine --source`.
- Evidencia numérica sanitizada: `docs/lab/evidence/JM_R2_CONCURRENCY_20261130.json`; muestras /proc detalladas privadas en la VM.
- **11 tests PASS Mac y 11 PASS Linux**, incluidos admisión/cola y aislamiento. Compilación y diff-check PASS.
- No se ejecutaron Stage/Push/Music/Mixer, renders, cambios en MAIN/FER/Companion/Core415 ni nuevos tokens/recursos. Público JM portal/broker activos e intactos: **99db0ed/e8d50a4/f15ff91**.
- No se detectaron bloqueo de B o consumo excesivo en el escenario. Falta estrés de **varias transferencias S3 simultáneas**: cuatro archivos largos pueden ocupar los cuatro ejecutores; esta prueba no garantiza prioridad de control bajo esa saturación ni SLO público.

Rollback: candidato sin activar; el listener puede volver a su implementación inline anterior sin cambiar protocolos o datos. Mantener controlador R2 compatible con los workspaces que dependan del bucket. Siguiente paso separado: estrés multitransferencia y presupuestos antes de preflight/rollback/aceptación visual y eventual publicación.
