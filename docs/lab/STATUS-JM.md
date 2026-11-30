# STATUS — laboratorio Chema / JM

## Público preservado
- Montara **99db0ed**, Engine **e8d50a4**, Mixer **f15ff91**. MAIN/FER/Companion/Core415 intactos.
- Rama feat/jm-r2-private-media-20261130; **NO activada públicamente**.
- Stage, Push frío, Music y Mixer API PASS anteriores conservados; no repetidos.

## Concurrencia R2 real — 30/11/2026
- Base 6535009. Vídeo TuneUp completo **148.195.805 bytes**, 9 partes reales sin throttling/S3 simulado.
- **16 operaciones de Owner B solapadas con peticiones S3 reales**, latencias 11,59–17,87 ms; mediana 13,67 ms.
- Multipart **11,77 MiB/s**; fase cliente archivo/readback/controles **19,52 s / 7,24 MiB/s**.
- CPU broker fase 3,55 s; campaña 16,93 % de un núcleo; VM ocupada 3,70 %.
- RSS broker pico **104,28 MiB**, disponible VM mínimo **29,86 GiB**; scratch observado **282,77 MiB**.
- Listener existente compartido por función: **4 ejecutores / 8 admisiones**, novena rechazada, recuperación **14,43 ms**.
- Owner/workspace ajenos, generación antigua y referencia de A desde B rechazados.
- Interrupción local tras parte real → resume omite parte validada y SHA íntegro; abort real → NoSuchUpload.
- Cancelación probada en adaptador tras interrupción, NO UI/IPC de archive activo.
- Cierres/cgroup/evicción propios QA, temporales/copia entrada/objetos propios retirados; original TuneUp rehasheado intacto.
- **11 PASS Mac + 11 Linux**, compilación y diff-check PASS. No nuevos servicios/tokens ni desactivar protecciones.
- PrivateNetwork/DynamicUser y S3 sólo host conservados; SessionStore QA, no nuevo Google/Brave E2E.
- Público JM activo; **43 GiB libres redondeados**. MemoryMax público infinity / TasksMax 35470, sin cambios.
- Informe: docs/lab/JM_R2_CONCURRENCY_20261130.md y JSON sanitizado en docs/lab/evidence/.
- PASS del escenario **1 transferencia + otro Owner**; no capacidad máxima/SLO.
- Pendiente estrés multitransferencia (4 archivos podrían ocupar pool), presupuestos/preflight/rollback y aceptación visual antes de publicar.
