# JM — private media recovery and single Companion check, 01/12/2026

Base deployed: Montara 5c95954, Engine cac3f6e, Mixer f15ff91. Only LAB-JM is in scope.

## Findings and repair
The affected worker accepted project open/status/editor-state and rejected POST wizard/draft with 403. The broker generation and Owner/workspace registry match the private R2 catalogue. Several completed legacy Uploads records reference missing bytes, with no corresponding catalogue entry. The uploads predate the R2 activation. This proves a missing-source condition, not a foreign Owner; it does not establish when or by which operation the old sources disappeared. Current R2 checkpoint removes only readback-verified, catalogued bytes. No evidence establishes deletion by the latest deployment.

Exact size/edge-fingerprint matches were found in the authorized Mac sources/cache, read-only. Recovery restores missing registered paths only, with complete SHA-256 transfer checks, original metadata preserved, no new project, no import endpoint and no render. Each source must be archived and readback-verified in R2. Private per-file evidence stays outside Git.

Workspace Gate distinguishes a structurally validated but absent source (409 private_media_missing) from foreign/unregistered/symlink paths (403). It never allows processing with missing bytes. The error explains the missing source without suggesting reinstalling Companion. With R2 opted in, the gateway rejects absolute paths outside the operator-derived Owner root before cloud I/O (including mapping keys). The first public negative test returned a safe but misleading 503 from the broker; this boundary corrects it to 403 without weakening the worker checks. Reopened Continue retains its project ID; the mixed-session fresh-draft exception remains.

Back to footage worked during the initial live Brave check. The defensive repair guarantees local return even when optional preview/history cleanup fails, invalidates failed-attempt callbacks, keeps selected inputs/identity and never cancels backend work implicitly. The original navigation/history mechanism and tests/e2e_navigation.py were reviewed, including durable recovery 4f6d373/c510aa5 and G01 67f7f35 / merged PR #287; no wholesale historical merge.

The obsolete Companion banner is removed from HTML, CSS, functions, listeners and browser bridge. Existing central connection detection/action is retained; its shared status distinguishes connected, blocked, unverified/unreachable and Engine incompatible. An unreachable transport is not proof of an update requirement. Original-quality export still compares the actual Engine against its recipe; upload capabilities are retained.

## Focused validation before activation
- Mac: 44 Python tests + 22 subtests PASS (workspace gate, browser surface, storage guard, R2 workspace and broker lifecycle).
- Node: 12 tests PASS (bridge, error return, project identity, connection states, banner removal, preview isolation).
- Initial Mac test attempt used a noncanonical /var temporary alias; rerun with TMPDIR=/private/tmp passes. No security relaxation.
- No complete renders or broad E2E performed. Actual restoration, immutable activation and public acceptance are recorded below when completed.

## Rollback
Keep deployed 5c95954/cac3f6e immutable. Close workers only through authenticated Owner/broker idle checks and wait for stopped/cgroup confirmation before activation. Back up SQLite consistently and JM configuration. Change only JM bundle paths; preserve R2, quotas, PrivateNetwork/DynamicUser, host-only credentials and exact JM writable paths. Rollback to 5c95954 remains R2-compatible and retains newly archived sources; never revert to a VM-only runtime.

## Recovery evidence
Four sources required by the saved project restored: **554,197,540 bytes**. Each matched its completed upload record by size/edge fingerprint; transfer SHA-256 and actual R2 readback verified. **252 JSON metadata files byte-identical** through restoration. Other cached copies remain untouched; temporary transfer bundle is not the permanent store.

Immutable preflight found two changed generated .pyc files in the prior bundle; all source files matched. New inventory excludes generated Python cache, and JM processes disable bytecode writes. Linux 44 tests +22 subtests and real isolated launcher boot/close passed before first activation. Public authenticated reopen/audio/review/result succeeded, including result match in R2; first negative cross-owner test exposed the 503 classification fixed above. Final activation evidence follows.

## Final acceptance — e358ff9
- Linux **65 tests +52 subtests PASS**. Mac **48 portable tests +22 subtests PASS**; Node **13 PASS**. The full Unix gateway attempt on Mac is not a PASS: its Linux SO_PEERCRED API is unavailable. Those original tests pass on Linux, without replacing credentials with mocks.
- Public HTTPS: ensure → new generation → open the existing affected project → status/project/editor-state/review/audio/result **200**. Sources from the originally rejected draft now pass the unchanged strict media validation.
- Existing result: **9,912,949 bytes**, SHA-256 **2171010acf1d3bcf7bccff9ee94af29fcd28c95e430096fb1c4af82ae448d4d4**, matching the R2 receipt. No rerender.
- Cross-owner project open **403** after the pre-hydration boundary correction. Editing artifacts/editor-state and all project settings unchanged through reopen and download.
- Two authenticated idle closures, consistent SQLite/config backups and immutable releases; protected services retain their PID/state. Final web/worker Engine remains cac3f6e, Mixer f15ff91.
- Public API acceptance uses a temporary server-issued session of the affected Owner, revoked afterwards; not a new human Google Login. Brave acceptance and final free space are recorded separately below.

## Continue acceptance correction — from 5e6251d
The public GET checks above were **not** a Continue acceptance. Brave POST wizard/draft still returned 503. The broker rejected `project.inputs.videos[1].normalized.path`: `Cache/proxies/ad41dc6cbbf89ce16d214611.mp4`, an old derived normalization reference with no local file/catalogue receipt. Engine's successful draft response includes the entire saved project snapshot; recursively treating that metadata as newly produced media was the cause. G01 and the unchanged Engine draft handler confirm registration/persistence, not a new render result.

017de1e separates only the `project` snapshot envelope for this exact draft contract from the archival scan. The complete response remains unchanged. A separate new result/output still requires the same broker archival/receipt checks and fails closed if unavailable. No arbitrary missing-file ignore, receipt fabrication, cache-path remap or source substitution. Keeps ebccd15/5e6251d.

RED: exact response regression 1 FAIL/2 PASS (503). GREEN: 3/3 PASS, including actual-output and missing-output safety. Linux final 82 tests +52 subtests PASS; Mac focal 50+4, Node 13. Immutable launcher PASS. Public POST/Brave and final preservation evidence follow after activation.

## Brave real — Continue PASS, 017de1e
Sesión Google ya existente, URL pública normal y mismo proyecto afectado; no identidad sintética ni proyecto sustituto para esta aceptación. Back to footage devuelve los tres vídeos y el máster. Tras recargar la revisión activa, Continue abrió **Your reel**; Network de Brave mostró POST `/urano/v1/native/rpc/api/v1/wizard/draft` **200**, 54.077 bytes descomprimidos, **2,33 s**. Back → Footage → Continue repitió **200**, **2,54 s**, con el mismo editor de cámaras/POV. No se pulsó Make the edit ni se reimportó. Se dejó esa pantalla y las dos solicitudes en Network para inspección.

Comparación privada antes/después de ambos POST: identidad/recuento de proyectos, **inputs completos**, fuentes, **todos los artefactos de edición**, captions, settings y recibos R2 de subidas **idénticos**. Sólo navegación/autoguardado de fase progresa normalmente. El banner Companion histórico no está; el estado central mantiene el aviso real de incompatibilidad para exportar originales, sin cambiar Companion. Este PASS no equivale a un nuevo render ni a certificar todos los módulos.

## Cierre verificado
Tras los POST reales, la descarga HTTPS anterior se repitió: **9.912.949 bytes**, mismo SHA-256 **2171010acf1d3bcf7bccff9ee94af29fcd28c95e430096fb1c4af82ae448d4d4**, coincide con R2, sin render. Journal del worker final (generación 15): dos POST draft 200 y ningún POST de render durante la aceptación. Portal/broker activos desde bundle 017de1e; Engine cac3f6e enlazado y cargado, Mixer f15ff91. DynamicUser/PrivateNetwork, ausencia de credenciales S3 en worker y cuotas del broker 512 MiB/CPU200%/Tasks128 comprobadas. Servicios protegidos sin cambios de esta intervención. Libre final **37.44 GiB**.

Estado: **P0 Continue resuelto con aceptación real en Brave**. No se certifica un nuevo render ni toda la aplicación. Rollback: bundle 5e6251d compatible con R2, restaurando los drop-ins/env privados del backup consistente tras cierre Owner reconocido; conserva objetos R2 y medios recuperados. Sin edición de bundles activos ni retorno a almacenamiento VM-only. Evidencia pública sanitizada: `docs/lab/evidence/JM_CONTINUE_P0_20261201.json`; inventarios/restauración/per-file hashes/backups y trazas detalladas quedan privados.
