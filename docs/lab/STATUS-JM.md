# STATUS — laboratorio Chema / JM

## Auditoría transversal API — 29/11/2026
- Rama `fix/jm-api-route-parity-20261129`; código portal+editor desplegado `c5e1e58ad8ecec0f6ac3c06502562591ec574049`.
- Conserva Captions `9a717df` y Whisper `ae504a1`; small instalado. No nueva inferencia ni render en esta fase.
- Inventario AST: 308 puntos (225 servidor, 22 Companion, 61 dinámicos); 151 combinaciones únicas método/patrón servidor.
- Ejemplos: 68 admitidos, 78 bloqueados/pendientes, 2 metadatos, 3 expresiones auxiliares. No son 151 endpoints funcionales certificados.
- Corregidos 7 GET JSON Show y timeline kind show/podcast/story, sin rutas arbitrarias ni inicio de renders Show.
- Corregidos reproductor/descarga de Mixer: adjuntan sesión+CSRF+generación mediante bridge, sin exponer medios directamente.
- Bridge ahora rechaza métodos estáticos incorrectos y query keys duplicadas igual que gateway. PATCH timeline sigue limitado a music.
- Prueba nueva compara inventario vivo con ledger revisado, bridge real y clasificadores Python; nuevas rutas no revisadas fallan.
- Workflow pequeño de correspondencia preparado para PR; no se afirma un resultado GitHub Actions no ejecutado.
- Linux aislado: 50 PASS + 503 subtests PASS, 14.34 s; incluye dos Owners, sesión, CSRF, generación, métodos/query y Unix FD reales.
- Handlers Show en fuente REAL del worker: 8/8 GET registrados, sin arrancar aplicaciones ni renders.
- Node bridge PASS, incluidos blobs autenticados de Mixer con espacios/Unicode. No aceptación visual nueva en navegador.
- Mac: 33 PASS + 473 subtests con TMPDIR=/private/tmp; bridge PASS. Primer intento con /var temporal tuvo 6 fallos de alias /private/var; no se debilitó la guardia.
- Despliegue solo portal JM 8130; broker/worker intactos. Worker Montara `8ee1413`, Engine `2afcb03`, Mixer `f15ff91`.
- Postflight HTTPS público health 200 y nuevas rutas privadas sin sesión 401; hashes servidos/código iguales a lo probado; servicios/PIDs protegidos y 44 JSON del proyecto idénticos.
- Libre observado tras despliegue: 2.14 GiB; no ampliaciones ni recursos nuevos.
- Rollback: restaurar copia privada de portal.conf + release.env anterior, daemon-reload y reiniciar solo portal JM tras comprobar inactividad.
- Pendiente ALTA: Show scenes/medios/escrituras, Mastering con validación propia de fuentes, multipart reference del Mixer.
- Pendiente MEDIA: Push packs, Music biblioteca/import/fuentes externas, productores de URLs dinámicas y pruebas UI por módulo.
- No abrir estas familias por comodín. Ver contratos y motivos por patrón en `docs/lab/JM_API_ROUTES_20261129.md` y ledger de tests.
- MAIN/FER/Core, infraestructura, Companions y medios de usuario no modificados. No se certifica auditoría funcional completa.
