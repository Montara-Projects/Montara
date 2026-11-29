# STATUS — laboratorio Chema / JM

## Encuadre y zoom — 29/11/2026
- Rama `fix/jm-framing-20261129`; parte de e80bf09 y conserva contratos/Captions/Whisper previos.
- UI candidata `44e8b38`; pin reproducible `a95814f`; Engine `2ce8b0a`, descendiente de 2afcb03.
- Referencias G04 f819e7d, G05 bdcd2784/e07970e, G10 b01f2bae/ec78ce49 consultadas. Sin downgrade ni reconstrucción.
- Causa: clamp anterior al cálculo del rectángulo vertical; export hacía crop inicial proporcional a la cámara; visor WebSphere fijo 16:9.
- Candidato: ejes H/V separados del zoom; recorte Push 9:16 antes de limitar centro; visor 360 portrait con la proyección correcta.
- Stage conserva geometría anterior; letterbox/mix conservan tratamiento. No imagen inventada fuera de los límites del original.
- Guardado por toma, revisión y apply_to_source=false conservados; movimiento y cámaras hermanas permanecen independientes.
- Caché cambia solo en flat crops Push afectados; no invalidación global por Save shot.
- Mac 32 PASS (8.53 s), Linux 32 PASS (9.62 s); frontend 9 PASS; bridge PASS; correspondencia 3 PASS + 453 subtests.
- FFmpeg real: cuadros sintéticos, pan con zoom 1, vertical, píxeles review/export y esfera portrait. Solo frames/clips focales ~1 s; no render completo.
- Fixture histórico corregido: cámaras vacías duplicadas causaban saneamiento de ingest; contenidos distintos y nombres reales, sin debilitar validación ni expectativas.
- Evidencia visual examinada en Mac. No nueva aceptación humana Brave ni render nativo Companion.
- **DESPLIEGUE BLOCKED**: worker JM done, pero operador UID 986 no puede atravesar directorio de socket root:root 0700.
- Intento de cierre por broker falló con PermissionError; no systemctl stop de worker, SQL write ni cambios de permisos/grupos/capacidades.
- Portal anterior reanudado; conserva e80bf09 y Engine 2afcb03. Bundles candidatos inmutables preparados, no publicados.
- Desbloqueo: cierre Owner autenticado de esa sesión mediante API existente y confirmación stopped/cgroup vacío; después repetir preflight y activar solo JM.
- Postflight: portal/broker activos, HTTPS público 200, e80bf09 confirmado; libre observado 2.07 GiB.
- Backup/rollback portal+broker+env preparado. No retirar copias necesarias ni cambiar alias compartidos.
- MAIN/FER, Companion, Mixer y proyectos intactos. Informe: docs/lab/JM_FRAMING_20261129.md.
