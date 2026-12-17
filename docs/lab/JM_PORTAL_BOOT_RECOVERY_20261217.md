# Recuperación del portal LAB-JM tras reinicio — 17/12/2026

## Incidente

A las 20:52:32 UTC el usuario recibió Cloudflare 1101, Ray `a6b8cfe92af378c3`. Se reprodujo HTTP 500 desde la URL privada sin sesión.

La VM había reiniciado alrededor de las 20:43 UTC. El broker estaba activo, pero el portal había fallado: su `ExecStartPre` esperaba el socket durante diez segundos y terminó con código 124. El servicio tenía `Restart=no`; permaneció caído aunque el socket apareció después. `After=` con un broker de tipo `exec` no espera a que su socket esté disponible.

Se comprobó la presencia del socket y se inició únicamente el portal JM existente. La misma URL pasó a HTTP 302 hacia `/urano/v1/google/start`, con `Cache-Control: no-store`. No se modificó Cloudflare ni se eludió el inicio de sesión. La conexión de la app Cloudflare requería reautenticación; no se obtuvo la traza interna de su excepción. La relación entre portal caído y respuesta pública se verificó antes/después, sin afirmar una excepción JavaScript concreta.

## Corrección permanente

`deploy/vm/jmlab-portal-readiness.conf` mantiene el guard del socket, aumenta su espera a 60 segundos y configura reinicio del servicio ante fallo con cinco segundos de intervalo. El arranque queda limitado a 75 segundos por intento. Un stop explícito sigue deteniendo el servicio; no se modifica el autoapagado de la VM.

Instalación exclusiva en el drop-in `99-broker-readiness.conf` de `montara-h4-jmlab-portal.service`, con copia previa de la configuración y `systemctl daemon-reload`. No se reinicia la VM, el broker ni el worker de una edición para aplicar esta política.

El bundle de aplicación permanece en `041a6ce`, Engine `e23ad5bb`, renderer aprobado `f79750d`. El fix es de arranque del servicio, no de montaje ni de pines.

## Datos y límites

Los 106 planos siguen guardados; el prefijo de 71 planos coincide exactamente con la copia protegida y se conservan los 35 automáticos finales. Todos los tiempos, inputs y sync_map coinciden con esa copia. project.json contiene además una vista de músico y una fecha de modificación posteriores: no se declara idéntico al backup ni se restaura, para conservar esa edición de metadatos. La reparación de arranque no reescribe el proyecto.

Validación systemd aislada PASS: socket disponible a los 12 s → arranque correcto en 12,10 s; primer intento agotado (timeout de prueba reducido a 3 s) → un reintento y arranque correcto en 8,33 s. Las unidades y sockets temporales de prueba se retiraron después. Configuración efectiva del portal comprobada: espera 60 s, presupuesto 75 s, Restart=on-failure/5 s. Copia previa privada: `montara-jmlab-boot-20261217T205629Z`. No se ha forzado un reinicio completo de la VM ni se certifica un nuevo recorrido Google/Stage en Brave por este incidente.
