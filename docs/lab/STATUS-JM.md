# STATUS — laboratorio Chema / JM
Actualizado: 18/12/2026. Rama `fix/jmlab-large-edit-plan-20261216`.
## Runtime LAB-JM
- Último bundle portal/broker: **e71252325a55ae3718077222a7d4ce82a9b6ff7f**; VM existente arrancada, servicios LAB-JM activos y entrada HTTPS responde 302 hacia Google.
- Engine API desplegado: **c9a96b6ba576552ea2ad3388c02c4663038d0b40**; proof/manifest y metadatos del montaje verificados durante activación.
- Mixer: **f15ff91c1b80fc5f157099dcd9451d958d553ae6**; perfil nativo LAB-JM en `47820`: **c9a96b6ba576552ea2ad3388c02c4663038d0b40**. QA `47830` y el perfil Work conservan sus motores anteriores.
- `main` remoto observado: **e708990a71926d35e5f908e5bfa007b544a43c21**. Cambios sólo en ramas/LAB-JM, sin fusión main/FER.

## Disponibilidad — 17/12, 20:55 UTC
- **PASS:** acceso recuperado tras 1101; portal no arrancó tras reboot por espera de socket de 10 s sin reintento. Política 60 s + reintento 5 s aplicada sólo JM; pruebas systemd de demora/reintento PASS. [Incidente](JM_PORTAL_BOOT_RECOVERY_20261217.md).

## Montaje y conservación
- **PASS:** sincronización silenciosa automática anterior, tres cámaras admitidas, sin anclaje manual; [evidencia](JM_AUTOMATIC_SILENT_SYNC_20261217.md).
- **PASS:** 106 planos; primeros 71 exactamente intactos respecto a la copia protegida. El plan actual incluye 74 ajustes humanos, también conservados durante el despliegue.
- **PASS:** tiempos y sync_map conservados; project.json tiene una vista musical nueva guardada posteriormente. No restaurar la copia antigua sobre esa vista.
- Dirección usa fuentes reales, ejemplos humanos, actividad/exposición/expresión disponible y energía/frases musicales; evita ciclos cortos.
- Fijas: generales, detalles, pausas y paneos horizontales/verticales; móviles conservan el movimiento del operador.
- **BLOCKED solos:** el análisis musical guardado tiene 1.337 beats y 38 secciones, pero **cero** eventos de instrumento; por eso el selector no puede priorizar solos. No hay aceptación artística humana del tramo final.

## Fluidez y pruebas
- Edit muestra imagen guardada/indicador inmediatamente; apertura cancelable, metadatos y clips con precarga limitada.
- Galería no espera vídeos ni lotes de tres tarjetas; Save actualiza el plano y conserva contexto de revisión/cortes.
- Caché de documentos acotada e invalidada por identidad; nuevos planes no repiten análisis por plano.
- A/B misma VM/copia: metadatos calientes ~1,0 →0,01 s; imagen preparada 2,08 →0,062 s; guardar 5,11 →1,17 s. Sólo backend; frío/red aún pendientes.
- Gateway: controles calientes sin recuperar todo R2; status frío conserva recuperación y apertura verificadas; Save/borrador recuperan fuentes registradas del plano.
- **PASS Linux:** 229 Engine; 20 portal /24 subpruebas; 39 gateway/Owner /34 subpruebas; 43 JS; 2 pruebas de diálogo en Brave de desarrollo.
- **PASS E2E Stage Linux sintético:** render, descarga/decodificación completa, recarga/navegación, Edit/Save, restauración y añadir archivo.
- Core/receta aprobados verificados; estabilización, prioridad del editor y borradores desplegados recuperados en Git sin cambiar renderer.

## Calidad y tiempo del último MP4
- **PASS diagnóstico:** 106/106 planos desde tres originales verificados, cero proxies; 528,30 s de vídeo, 3.191,76 s de exportación, 3.076,68 s en segmentos.
- **PASS desplegado y local QA:** límite de zoom para nuevas decisiones automáticas, corrección de luz y lectura ordenada del disco externo; 40 pruebas Engine Mac, 37 Linux y 3 Companion. Dos planos aislados: 26,99 s serial frente a 42,65 s en paralelo; un trabajador Mac externo.
- **PENDIENTE:** nueva exportación de 106 planos y medición del objetivo de 20 min; recortes humanos altos intactos. Push: selector compartido y loop musical ajustable ~30 s, pendiente.

## Pendiente
- **BLOCKED comprobación final en Brave real:** el control de pantalla devuelve tamaño 0×0; no certificar Play/edit HTTPS tras el último despliegue.
- Disco original conectado y MP4 previo conservado; la mejora de luz sólo aparece en un nuevo render. Companion LAB-JM compatible sin reinstalación.
- MAIN/FER, contratos Companion y DSP sin modificación; integración compartida y aceptación artística pendientes.
- Informes: [editor y dirección](JM_EDITOR_DIRECTION_20261217.md), [calidad y tiempo](JM_STAGE_RENDER_QUALITY_20261218.md). Coordinación en #216.
- **A12 local 26/12:** ExFAT publication, Photo Reel private/R2 simulation, borderless motion, review preloading and double-deck, reusable cache and 3 flat render lanes PASS locally; synthetic ExFAT 7.18→3.32 s. Pending Linux/R2 real/HTTPS, visual full render and cross-review. No deployment. [Acceptance](JM_A12_LOCAL_ACCEPTANCE_20261226.md).
