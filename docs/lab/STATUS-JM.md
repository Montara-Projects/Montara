# STATUS — laboratorio Chema / JM

## Público preservado
- Montara **99db0ed**, Engine **e8d50a4**, Mixer **f15ff91**; portal/broker activos, mismos PID/inicios.
- MAIN/FER/Companion/Core415 sin cambios. Candidato R2 **NO activado**.
- Stage, Push frío, Music y Mixer API anteriores conservados; sin repetir renders.

## Candidato R2 — 30/11/2026
- Rama feat/jm-r2-private-media-20261130; código **7d72f39 + 2033397** desde 8e4ee34.
- Dos Owners/workers reales: 2 × 148.195.805 bytes, **18 partes R2**; tercer Owner con 24 controles.
- **23 operaciones solapadas con ambas subidas**, mediana 15,55 ms / máximo 32,96 ms.
- Archivo/readback/controles 21,95 s; caudal agregado **12,88 MiB/s**.
- RSS pico **138,94 MiB**; CPU VM 7,11 %; scratch observado **424,15 MiB**.
- Listener: 2 ejecutores de medios, 2 en cola; 4 ejecutores de control y 8 admisiones totales.
- 2033397 encola también open/ensure/close R2; BusyOwner con cola llena, sin fallback.
- Límite/cola saturada y control disponible: PASS focal. No nueva cancelación UI de archive activo.
- **41 PASS Mac / 41 PASS Linux**, sin skips; PrivateNetwork y DynamicUser conservados.
- Rollback R2 6535009: recuperación de copia exclusivamente remota y SHA completo PASS.
- Fallo de lectura remota conserva fuente local; cierre/verificación antes de evicción PASS.
- Bundle final **2033397**, 3.081 archivos/enlaces SHA verificados, root-owned read-only.
- Bundle rollback **6535009**, 3.075 archivos/enlaces verificados; 99db0ed intacto.
- Launcher inmutable 2033397: arranque real, FD editor, status y cierre confirmado PASS.
- Units/manifests preparados y verificados, sin cargarlos. Broker propuesto 512M/CPU200%/128 tareas.
- ProtectSystem strict; excepciones preparadas sólo para raíces exactas JM, no /var/lib/private global.
- Cuotas/nuevos permisos aún NO probados bajo carga en el cgroup público; sintaxis no es runtime PASS.
- Libre final **42,02 GiB**; original TuneUp rehasheado intacto, sólo copias/objetos QA retirados.
- Informe y evidencia: JM_R2_CANDIDATE_20261130.md y evidence/JM_R2_CANDIDATE_20261130.json.

## Continuación exacta
- Revalidar Owners/espacio/trabajos y backup consistente de metadatos antes de activar sólo JM.
- Verificar gateway real bajo cuotas/ReadWritePaths preparadas, aceptación visual y rollback coordinado.
- Mantener R2 en rollback; nunca volver a VM-only con archivos exclusivamente remotos.
- No extrapolar prueba de 141 MiB a concurrencia de 38 GB ni garantizar reserva global de todos los renders.
