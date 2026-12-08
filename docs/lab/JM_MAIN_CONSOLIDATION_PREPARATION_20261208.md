# Montara V1 — preparación de consolidación MAIN (no autorización de despliegue)
## Evidencia actual
08/12: MAIN portal servido desde jm-61a57fd9ad46df4a8cfc0ae9c3b270b28119e009, 27 drop-ins; broker /opt/montara/broker-h4-main-native, 1 drop-in. JM portal/broker 3f8708c, 3 drop-ins cada uno. Ambos activos. La referencia local origin/main =7113fd2801558cc31bf9b2c1bfab360c7faa40ca, comparación local con3f8708c:0 commits exclusivos main/124 exclusivos candidato,169archivos cambiados,20558 adiciones/820 borrados. No implica equivalencia entre Git y runtime MAIN ni verificación de HEAD remoto fresco. No fusionar ciegamente. G14 funcional y G15 R2/rollback son referencias independientes; G16 precisión CFR30 acotada. Retime plano cd7bc76 pendiente, 360/VFR y aceptación global pendientes. Core V2 es otro proyecto de FER, no se consolida aquí.

## Seis capas lógicas, no seis servicios
1. Presentación: Stage/Push/Show/Music/Mixer/Editor y bridge navegador. Unificar fuente de UI sin perder exclusivas MAIN verificadas; mantener perfiles nativos.
2. Acceso/API: Google, Owner/CSRF/generaciones, rutas revisadas, gateway; pruebas 403/409/503, sin compartir datos entre usuarios.
3. Aplicación: proyectos, sesiones, catálogo, colas, recuperación, cancelación, admisión y límites CPU/RAM; preservar exclusiones/identidad y contratos.
4. Audiovisual: Engine/Mixer, recetas, sincronización, cortes, audio, captions, 360, rendimiento; fijar pins reproducibles y pruebas de precisión.
5. Ejecución: broker/systemd/Companion Mac-Windows, jobs locales y servidor; mantener proof, DynamicUser, PrivateNetwork, cuotas y estrategia sin GPU innecesaria.
6. Datos: R2 privado, SQLite, cache, archivos y backups; separar configuración, secretos y datos del release. Layout/namespace por instancia, Owner histórico conserva rutas; no copiar configuración JM literalmente a MAIN. No borrar fuentes originales, no volver a un layout incompatible.

## Plan por gates
A. Cerrar D/general y deuda de retime/360/VFR con pruebas acordadas. Conservar versión G14 y nuevos oráculos G15/G16, no ampliar features.
B. Inventario focal read-only del runtime MAIN: hash de bundle, overlays efectivos y precedencia de 27 drop-ins, Git remoto confirmado, pins y funcionalidades MAIN exclusivas. Contrastar con JM; distinguir exclusivas reales de código duplicado. Coordinar con FER (#415) y no tocar su Core.
C. Construir candidato inmutable único en rama aislada a partir de la versión JM certificada, incorporando sólo exclusivas MAIN verificadas; organizar configuración declarativa por entorno, no 27 superposiciones. Mantener exactamente las seis responsabilidades anteriores sin microservicios nuevos. Revisar cada diff, no asumir que quitar drop-ins mejora latencia.
D. Diseñar migración no destructiva: mapa Owner/rutas/manifest/SQLite/R2, inventario SHA, backups consistentes, rollback que entienda rutas anidadas y nuevas escrituras. Ensayo con copias/fixtures sin usar datos reales como mutantes. Asegurar capacidad/autoapagado y 0 jobs antes de corte. No copiar credenciales ni R2 de JM a MAIN sin contrato.
E. Gate de producto: Stage/Push/Music/Full Session/Mixer/Show/Editor y Companion; HTTPS dos Owner aislados, recuperación sin render, Save/Swap, original-quality, captions/360; regresión sólo de cambios y aceptación humana representativa. No reclamar PASS por CI aislada. Preservar versiones anteriores verificadas.
F. Promoción sólo con aprobación explícita del propietario y coordinación FER, ventana de mantenimiento, backup/rollback probado, servicios protegidos intactos. Verificar MAIN público y recuperación por hashes. Mantener JM como rollback hasta que se certifique MAIN; retirada JM sólo tras nueva aprobación y export/backup verificados.
