# JM — admisión R2 y rendimiento público HTTPS, 07/12/2026
Runtime público comprobado 42be275 / Engine 83e7088. Rama local fix/jm-r2-owner-namespace-20261207, candidato dea58783b4bd8abf0650956da18f628f286e6a38. No activado.

## Admisión R2
- Causa del 503 anterior: ProtectSystem=strict y ReadWritePaths por cada Owner existente, nueva raíz fuera de lista.
- Opt-in operador MONTARA_JM_LEGACY_OWNER_DIRS: conserva rutas de propietarios históricos; los nuevos usan montara-h4-jmlab-owners-v1/nombre-digest dentro de /var/lib/private. MAIN y FER no cambian. Validación de padre, symlink systemd exacto, rutas 360 y montaje escribible antes de admitir worker. El pin de worker del repositorio se alinea con Engine83e7088 que ya está desplegado; no cambio de Engine.
- Linux: 65 PASS / 62 subtests, 1 prueba de gitlink excluida en copia sin .git. Pin contrastado localmente. Primeras regresiones Mac fallaban por rutas AF_UNIX largas y discrepancias heredadas; no declarar PASS general Mac de gateway.
- Prueba real aislada systemd255: broker con ProtectSystem=strict y permiso de escritura exclusivo en namespace QA (además del control temporal), iniciado ANTES de ambos nuevos owners. Dos DynamicUser diferentes, directorios0700; cada worker deniega lectura/escritura del otro. R2 real: ambos WAV 16.044 bytes archivados y recuperados SHA idéntico; traversal rechazado. /var/lib/private fuera del namespace sigue RO. Servicios protegidos idénticos. Fixtures retirados al finalizar.
- Pendiente: activar conjuntamente portal/broker con backup y rollback consciente del nuevo layout, congelar lista histórica de directorios, validar primer Owner real/sintético por HTTPS y cierre/reapertura. No revertir a un binario que ignore nuevos directorios una vez haya Owners anidados.

## Benchmark HTTPS/Brave
Public LAB-JM 42be275, Brave instalado headless aislado, Owner sintético histórico autorizado, dos cámaras640x360 CFR30, 15 tomas, cinco Save y cinco Swap. No se activa candidato de namespace para esta medición. Todos los POST de modificación HTTP200. Medianas:
- Abrir Edit visible 833,27 ms (GET shot 669,76 ms; owner61,1 / engine3,4).
- Save Shot cierre diálogo 862,48 ms (POST667,49 ms; owner73,5 / broker12,4 / engine11,5).
- Save Shot nueva miniatura visible 6336,81 ms.
- Swap nueva miniatura visible 2562,69 ms (POST825,92 ms; owner117,1 / broker12,3 / engine58,6).
- Tras Save: 10 GET review en 5 acciones, mediana821,46 ms; 5 GET timeline770,24 ms; 12 GET thumbnail764,56 ms; 5 GET preview1109,13 ms. Tras Swap: 5 GET review835,67 ms y 5 GET thumbnail850,65 ms.
- Server-Timing no separa R2 por sí solo: owner incluye diversas fases. No atribuir todo el residual a R2 o red. Evidencia: evidence/20261207/brave_https_benchmark.json.
- Prioridad: evitar refresh duplicados y peticiones seriadas tras Save; conservar revisión, actualización sólo de toma afectada, guards y recuperación. Medir nuevamente mismo fixture antes/después. No optimización implementada todavía.
- Proyecto previo del Owner QA reabierto HTTP200. Herramienta bloqueó comando de cierre/verificación final; no se intentó eludir. Worker QA generación7 sigue activo al último control; pendiente cierre por procedimiento autorizado con checkpoint y verificación de metadatos. No se declara cierre PASS. Sesión temporal, sin exponer credenciales. 31GB libres.
