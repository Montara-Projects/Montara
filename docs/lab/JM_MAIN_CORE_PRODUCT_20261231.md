# MAIN modular product lab (2026-12-31)

Status: isolated local candidate; not public release or production migration.
Core base: 4049ce0ceadb02c4a710da45e81769b31e17065f
Core lab revision: 31f78c94840b35793232824bc30f1cb5a46884ef
JM donor: acd4ffe; product base: 5904da2db6aa71b07852e70b1e498027a3943d57
Engine: 141451165b9bc79f075a05d58ba308b0b5cc3458
Mixer: f15ff91c1b80fc5f157099dcd9451d958d553ae6

One SQLite authority owns identity, projects, admission, priority, job/attempt,
source snapshots and verified artifact receipts; existing JM/Engine/Mixer
processes execute the work and are stopped before final settlement. The lab
schema 13 refuses legacy stores and legacy job admission. Server-side plan
lookup for the local commercial portal reads the same entitlement authority.
No shared Core/FER/JM/MAIN branch or live database is modified.

Real local acceptance with previously authorized QA media:
- Push: two photographs + video + M4A, vertical 1080x1920, 20.033s,
  all three visual sources represented, explicit loop 2.0--22.0s.
- Stage: video + M4A, horizontal 1920x1080, 20.000s.
- Mixer: two M4A sources, MP3 10.000s.
- All outputs decoded, hashes checked, served through authenticated local
  product API, another owner denied (404).
- Push interior waveform correlation 0.999487, measured phase displacement
  +45.125 ms; selected range metadata exact, rendered duration one frame
  longer than target. Existing circular crossfade is 25 ms. Exact seam
  certification remains open, not sample-exact certification.
- 17 integration/regression tests; 40 installed Core tests plus 104 subtests.
- Real journey evidence resides outside the repository under
  qa-real-core-product-v1 (report and authenticated-download JSON).

Not production ready: full existing browser editor workflow through this API,
trusted production Stripe event ingestion and quota reconciliation in Core,
R2 upload/storage accounting, durable recovery/cancellation of running jobs,
Linux/public real sign-in and render, Mac/Windows Companion integration,
production migration, DNS and publication. Fixture entitlements are not
real Stripe purchases; local authenticated tests use a fixture identity
provider, not Google. No production infrastructure changes.

Use tools/modular_real_product_journey.py on isolated real test media; package
includes pinned source only, not media, credentials or a deployment installer.
