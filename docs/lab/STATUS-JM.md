# STATUS — laboratorio Chema / JM
Actualizado: 12/12/2026. Rama `fix/jm-companion-permission-timeout-20261211`.

## Runtime público exclusivo JM
- Portal/broker: **f706d1a82c2b3cc818491a1d1056298ad24c1ac9**, sobre 9fe + 6f32cb3 + 8f28e2b.
- Engine API ab348e8; renderer 2b02cab; Mixer vendor f15ff91; Companion 0.6.16.
- Perfil Mixer exclusivo JM ad9169f73dca…; otros perfiles intactos, sin reinstalación ni cambio DSP.
- Bundle inmutable: 3.088 entradas; lectura/inventario sin privilegios PASS; portal /healthz 200.
- Broker 512 MiB/200 %/128 tareas; worker 6 GiB/600 %, PrivateNetwork/DynamicUser conservados.

## Brave habitual + HTTPS + Companion real — PASS funcional
- Sesión Google existente, copia del concierto real: 13 canciones/14 pistas/53:44; sin nueva importación/detección.
- Botón Export: mezcla local 82,5 s, 14 originales; DSP 63,6 s; progreso real de catorce pistas.
- Cero POST originales/segment; sólo el MP3 final se transfirió a JM/R2.
- Download MP3 real: 3.302.921 bytes, SHA f016ec232833…; estéreo 44,1 kHz/82,500 s; decode completo PASS.
- Cierre gen49 → cero medios gestionados locales → lectura completa R2 verificada.
- Reapertura gen50 en Brave, Play y recuperación HTTPS: SHA idéntico, sin render nuevo.
- Trece mezclas coinciden con los controles guardados; resultado existente conservado.

## Rendimiento público medido
- f706 resuelve referencia en el POST usando tabla Mixer Owner existente; elimina GET previo, conserva barrera atómica.
- Save Mix completo: 700/836/926/741/819 ms; mediana 819 ms, 5/5 <1 s; un POST por acción.
- Apply All: 898 ms completos, un POST/13 ventanas; antes ≥6.771 ms en 9fe.
- Aviso visual 1,0–3,2 ms; Mixer cacheado listo 194–256 ms, sin HTTP de Mixer (n=5).
- Mac: 8 nuevas Python + 13 JS PASS; 44 tests/4 subtests gates R2 PASS. Linux: 8 nuevas PASS.
- 44/4 Linux anteriores y paridad PCM cero reutilizados; no se repitió DSP ni se publica p95 con n=5.
- FAIL de objetivos pendientes: actividad real de preparación ~12,24 s; catorce pistas activas ~17,96 s.
- Carga fría: ≥90,18 s hasta últimas cabeceras de pistas; MP3 R2 21,77 s. No certificación global de fluidez.

## Cierre, conservación y reversión
- Generaciones 45–50 stopped, cero reservas/cgroups al finalizar; sin detenciones forzadas.
- Original idéntico: trece mezclas/dos resultados. QA conservada, Resume latest vuelve al original.
- Gen50: cero medios gestionados locales y cero temporales de descarga R2; recibo final SHA/tamaño correcto.
- Backups consistentes SQLite/configuración + 3.865 JSON; rollback inmediato a 8f preparado y ejercitado automáticamente.
- Primer arranque f706 revirtió por manifiesto 0400; permisos corregidos, inventario sin privilegios y activación final PASS.
- No restaurar DB antiguas ni borrar R2 al revertir. Aproximadamente 18 GiB libres; cero OOM, presión de caché observada.

## Continuación exacta y alcance
- [Informe/evidencias](JM_9FE_ACTIVATION_20261212.md): reducir hidratación/archivado redundante en preescuchas y preparación local-plan.
- No repetir importación/mezcla ya certificadas. MAIN, FER, Core, Golden References y VFR eb9411f sin modificaciones.
