# JM MAIN modular — primer bloque integrado (31/12/2026)

Estado: **candidato local de integración parcial. No desplegable.**
Rama local jm/main-modular-product-20261231, base JM acd4ffe. No modifica MAIN,
JM original, FER, Core/BRAIN donantes ni datos. Se conserva el candidato de estudio
desde MAIN 6b4b716 en el directorio hermano candidate. Las referencias no se mezclan
por overlays.

## Implementado
- La entrada invitada real JM utiliza las tarjetas y estilos del producto; en el
  modo local, el login pasa por la ceremonia HTTP de Core y su cookie de sesión.
- La UI local consulta y crea proyectos por la API original de Core, con contexto
  de sesión y propiedad verificados. Se adapta el portal comercial de JM al mismo
  identificador; usa el catálogo y ledger reales, sin otra sesión ni otro owner store.
- Adaptador interno de reservas: sesión y proyecto Core, reserva atómica JM.
  No hay ruta pública de subida en esta etapa, ni inventario físico R2/settlement.
- Ensayo offline de migración de identidades Google: preserva UUID por issuer+sub
  en DB Core nueva, nunca vincula por email, rechaza colisiones o proyectos existentes.
  Sólo fixtures, sin migrar datos reales.
- Legacy JM no cambia por defecto. La composición local rechaza montara.media,
  no habilita rutas de render, billing ni una segunda cola. El proveedor de OIDC
  usado en las pruebas no es Google.

## Evidencia
40 pruebas locales PASS (incluye pruebas de navegador real Brave, owner isolation,
sesión, proyecto persistido/reabierto, catálogo y ledger, reservas de bytes,
mig. de identidad y regresiones comerciales). Las pruebas previas de Core
36/103 subtests y JM 23 están en el directorio de estudio; no equivalen a Linux E2E.
Captura navegador en qa-modular-preview-v7/test_browser_core_login_create0/main-modular-browser.png.
Las pruebas detectaron CSP guest sin connect-src; se amplió sólo a self en el modo local.
Se verificó que la interfaz antigua conserva sus tests.

## Bloqueos para el producto completo
- Core export contract supports_export_location actual sólo video .mp4/.mov y
  audio .wav; no contrato de foto/M4A ni receta Push mixta. Se debe versionar el
  contrato y preservar clasificación por pistas, loops y frames del motor JM.
- Core JobStore actual una tarea global en ejecución y claim FIFO j.rowid;
  prioridad por plan, reserva de producción y recuperación deben incorporarse
  dentro de la misma autoridad, no ejecutar aparte commercial_render_queue.
- Existing GoogleOwnerStore y Core asignan UUID independientemente por subject:
  al migrar, preservar IDs; falta migrar catálogo, proyectos y R2 con inventario.
- Falta integración Stage/Push/Mixer/Companion, registro público real, OAuth
  dominio, email/password, Stripe Sandbox extremo a extremo y Linux E2E material real.
- FER STATUS congela V2; seguir #415 y decisión conjunta antes de promoción.
  No actualizar DNS/VM ni publicar este candidato.

## Paquete reproducible
tools/build_modular_local_bundle.py archiva sólo los árboles Git fuente pinados,
sin directorios de datos ni credenciales. Requiere dependencias de test existentes;
no incluye submódulos AV, binarios Companion, instalador de producción ni secretos.
Se verifica igualdad SHA256 construyendo dos veces y ejecutando las pruebas desde
una extracción separada.
