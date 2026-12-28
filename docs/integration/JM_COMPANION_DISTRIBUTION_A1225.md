# JM A12.2.5 — shared Companion distribution boundary

Based on FER I5a #223, I5b #224/#231/#238, reviewed exact origins #288, PRD #387, and modular Core ADR #415. One service and one protocol, two native installers, renderer runtime selected by origin and actual Engine identity. No provider or Owner worker dependency for distribution.

- Stable public routes: GET /urano/v1/companion/releases; GET /urano/v1/companion/download/mac?arch=x64|arm64; GET /urano/v1/companion/download/windows?arch=x64|arm64.
- Older read-only feed /montara/companion/releases remains compatible.
- In Owner, release storage is operator-controlled, default /opt/montara/companion-releases/<compatible-renderer-sha>/. Manifest schema 1 must match the renderer. Only signed Windows / signed and notarized macOS packages may be enrolled, after independent signature validation. The server additionally checks SHA256. Never grant the portal write access to release storage.
- Browser detects OS, uses high entropy architecture only when available; otherwise offers explicit processor choices. No fake download link if a verified package is absent.
- Windows tray build metadata MontaraWebsiteUrl and MontaraExpectedEngine selects exact allowlisted origin and target renderer. Health measures the real installed renderer for that origin, not a static claim. Older defaults preserved; no wildcard origin.
- For signed-build target set MontaraWebsiteUrl, MontaraExpectedEngine and MontaraUpdateFeedUrl to the release's reviewed origin, exact engine revision and legacy feed URL. The package must include/provision the actual corresponding renderer; these fields alone do not install it.
- Mac QA build currently downloads immutable source refs. Local-only editor/engine refs cannot be shipped with this script. Current Mac keychain has no valid signing identity; GitHub Windows CI last runs failed before usable step evidence, no Windows runner verified here. No distributable binary enrolled; source candidate is not a signed installer.
- No MAIN, FER or Core deployment. Reuse via the independent distribution module (accepts release_root and engine_sha injection). Avoid live overlays; package exact source.
