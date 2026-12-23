# Montara A10 — Auditoría de alcance previo a instalación

Entorno: `integrated-local-20261223`, aislado. No se ha instalado nada en JM Beta, MAIN o Core.

Leyenda: **Prueba** = hay prueba local automatizada aprobada; **Parcial** = código identificado pero falta aceptación real; **Ausente** = no se ha localizado implementación suficiente para afirmar funcionalidad. Una prueba sintética no equivale a aceptación con material real.

| # | Función solicitada | Evidencia / estado | Siguiente puerta de aceptación |
|---|---|---|---|
| 1 | Sincronización multicámara + master | Parcial: API Stage/Push E2E previa, `test_stage_sync_resolution.cjs` | Probar deriva y sincronía con múltiples originales reales y audio maestro |
| 2 | Selección inteligente de planos | Parcial: selección Stage existente; detector de cámara/operador falló al cargar en E2E anterior | Pruebas con músicos, solos, cámara visible y planos vacíos |
| 3 | Cámara 360° | Parcial: vistas y editor implementados; fallo histórico de fotograma negro; añadido reintento de carga en rama aislada | Importar 360 real, selector, panorámica, reencuadre y MP4 |
| 4 | Estabilización automática | Parcial: control de estabilización y test de UI, no certificación de ON por defecto en todas las cámaras compatibles | Comparar preview/export y valor predeterminado en fuentes reales |
| 5 | Edición de planos | Prueba: 6 pruebas navegador anteriores y regresión de edición; no certificación de ausencia de microcortes en vídeos reales | Inspección de cortes con material real |
| 6 | Fotos con audio | Parcial: pruebas Stage foto; Push Pack actual toma un vídeo fuente, no flujo de fotos con audio verificado | Implementar contrato específico y E2E fotos+audio |
| 7 | Velocidad de fotos | Ausente de Push Pack verificado; existe velocidad por plano de vídeo en cut-editor | Implementar modos de foto lento/normal/rápido y prueba |
| 8 | Bucle conversacional | Ausente del flujo Push Pack verificado | Definir extracto ancla, duración y repetición, después E2E |
| 9 | Ritmo musical | Parcial: 4 reels por energía y marcadores musicales probados en Push Pack | Beats y loops reales con previsualización repetible |
| 10 | Subtítulos | Prueba: recortes, palabras, estilos y exportación ffmpeg en Push Pack | Inspección visual con audio real y MP4 |
| 11 | Exportación vertical | Prueba: Push MP4 1080x1920 H.264/AAC en E2E anterior | Repetir tras integración final |
| 12 | Preescucha musical | Parcial: caché de resultados y botón de reintento; se preparan múltiples resultados en paralelo, no lote explícito 3×3 | Prueba de cambio inmediato, priorización y presupuesto de memoria |
| 13 | Mezcla | Parcial: mixer fijado, pruebas de cache y acceso a fuentes | Full Session real y aplicar mezcla a todas las canciones |
| 14 | Companion real | Parcial: tests unitarios y simulados, no certificación Full Session/Companion real | Ejecutar en máquina del usuario con Companion instalado |
| 15 | Privacidad de originales | Prueba: tests de acceso a fuentes del mixer; certificación integral de tráfico pendiente | Captura de red en mezcla real, confirmar ausencia de originales |
| 16 | Proyectos | Parcial: guardar/reabrir Stage y Push probados; borrado R2 testado | Reapertura en frío y recuperación después de cierre real |
| 17 | R2 | Prueba: test de archivo de proyecto y borrado, no integración real en esta ejecución | E2E remoto R2 con credenciales y almacenamiento aislados |
| 18 | Nombres duplicados | Parcial: pruebas de rechazo de nombres duplicados; UX Replace/Rename/Cancel no acreditada | Diseñar y probar resolución explícita de colisiones |
| 19 | Análisis persistente | Parcial: caché de análisis en `montara.js` y pruebas de caché de transcripción | Invalidación selectiva y recuperación entre Stage/Push |
| 20 | Rendimiento | Parcial: pruebas de rendimiento de mixer y caché; no nueva medición de latencias de edición/render | Presupuesto de tiempos frío/caliente y E2E de 20 minutos |

## Verificación ejecutada en esta revisión

- Pytest focalizado (Push, 360 Companion, caché de mixer, privacidad, R2): **66/66 PASS**.
- Node (suite JS completa, incluido nuevo test de reintento 360): **174/174 PASS**.
- Seguridad del transporte Linux: **6/6 PASS** en certificación previa, no auditoría integral.
- E2E Stage+Push de exportación: PASS previo, **no repetido todavía en esta revisión**.
- Navegador Brave Stage: **6/6 PASS** en esta revisión.

## Regla de despliegue

Este documento NO declara las 20 funciones listas. El candidato congelado anterior permanece intacto. Una nueva versión se construirá y certificará solo cuando se acepten los contratos pendientes. Ninguna instalación autorizada.
