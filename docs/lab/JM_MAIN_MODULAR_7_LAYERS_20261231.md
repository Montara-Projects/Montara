# MAIN modular — propuesta de migración JM / FER, 2026-12-31

Estado: propuesta, no GO de despliegue. MAIN, FER, Core y datos de clientes inmutados.
Base JM comercial observada: 2d9684a08b914429cfc647a7f4e5d47c29b9edca.
No confundir módulos lógicos, procesos y capas de configuración systemd.

## Fuentes revisadas
- Montara [#415](https://github.com/Montara-Projects/Montara/issues/415): auditoría histórica de 27 drop-ins, alternativas y elección de monolito modular/recetas inmutables; no eliminar overrides por conteo.
- [#419](https://github.com/Montara-Projects/Montara/issues/419): H4.3 Windows físico acreditado para otra versión; H4.4 autoridad común/admisión, referencias Core 72–76 y BRAIN 104.
- [Core PR84](https://github.com/Montara-Projects/Montara-Core/pull/84): integración fuente full-song, persistencia y leaf7d, 61 rutas disjuntas, merge 17/12.
- [Core PR85](https://github.com/Montara-Projects/Montara-Core/pull/85): receta cliente Win/Mac, draft, no build/deploy.
- [BRAIN PR114](https://github.com/Montara-Projects/MONTARA-BRAIN/pull/114): receta de servidor protegida, manifiesto y hashes; pins finales pendientes en ese documento.
- [BRAIN PR116](https://github.com/Montara-Projects/MONTARA-BRAIN/pull/116): continuidad operativa y candidatos congelados.
- Montara #416, #417, #422, #423: contratos, pruebas y referencias funcionales JM.

## Diseño objetivo: siete responsabilidades, sin siete motores
1. Entrada HTTPS y enrutamiento: TLS, edge, proxy. Sin reglas de negocio.
2. Portal web/API: un Push mixto, Stage, Mixer, cuentas, UI comercial; sesión/CSRF y gateways cerrados.
3. Core común: identidad, autorización de recursos, catálogo, proyectos, recetas, derechos por plan y contratos tipados. Reusar Fer, no duplicar autoridad.
4. Persistencia: catálogo y almacenamiento por propietario; adaptador R2 o local, referencias verificadas, cuotas y reservas atómicas, limpieza segura.
5. Admisión/ejecución de trabajos: broker y cola, reservas de CPU/RAM/disco, estados idempotentes, cancelación, prioridades, protección contra inanición.
6. Motor multimedia: análisis musical, edición, Mixer, Push/Stage, render/captions; recetas versionadas y worker aislado por propietario. El mismo motor para fotos/vídeo.
7. Companion: cliente Mac/Windows, ejecución local y descargas verificadas, mismo contrato de receta, pines específicos por plataforma.

Stripe llega al módulo 3 por webhook firmado, idempotente y con plan verificado; no autoriza por datos del navegador. Los módulos 4 y 5 aplican límites antes de asignar recursos; identidad independiente de proveedor. No sustituir R2 ni VM como requisito de esta migración.

## Objetivo de configuración física
Proponer una unidad base más cuatro fragmentos permanentes: seguridad/aislamiento, parámetros de instancia, presupuesto de recursos, manifiesto de versión y adaptadores (este último puede separarse en dos si es necesario). Máximo seis capas permanentes, una excepción temporal con propietario/fecha de caducidad. Consolidar directivas efectivas conservando precedencia, resets de listas y dependencias. Los secretos quedan fuera del manifiesto y se referencian por mecanismo seguro. El recuento definitivo requiere inventario actual, no la cifra histórica.

## Orden de trabajo
A. Inventario read-only: unidades, drop-ins ordenados, dependencias, sockets, servicios, rutas, hashes, permisos, puertos, variables por nombre (sin valores secretos), contratos y uso real. Mapear cada override a un módulo y su justificación.
B. Fijar baseline JM/Core/FER, recetas y artefactos con checksum. Comparar árbol de archivos y contratos H44; detectar duplicidades y divergencias. No cherry-pick masivo.
C. Generar release inmutable en laboratorio separado; reproducir configuración efectiva y límites. Desplegar sólo el nuevo candidato privado, sin reutilizar proyectos reales para pruebas destructivas.
D. Pruebas: autenticación, aislamiento cruzado, R2 cold/warm, admisión y recuperación, Stripe test, cuotas, Push mixto, Stage, Mixer, captions, loops, Windows físico y Mac. Una aceptación audiovisual completa por variante imprescindible; usar datos autorizados.
E. Medir arranque, RAM/CPU/disco, latencias, colas y exportación contra baseline. Fallo no regresivo bloquea promoción. Revisión individual de Fer y JM, rollback por manifest anterior, respaldo consistente.
F. Sólo tras doble GO explícito: plan de transición MAIN, ventana, validación pública y rollback. No usar MAIN para probar.

## Puertas pendientes
- JM: reserva real de bytes de salida, entrega 400/1080/2160 autorizada de extremo a extremo, render público autenticado.
- Companion actual Windows: CI reciente no acredita candidato; hash del parche legado no coincide con renderer actual. Preservar reparación antigua, separar artefacto vigente, CI y prueba física de instalación/Connect/render/descarga.
- La cola comercial queda para testers según decisión JM, sin convertirla en garantía de latencia.
- No declarar siete capas logradas hasta inventariar y demostrar equivalencia efectiva.
