# MAIN modular certification increment (2026-12-31)

Local candidate only. Do not publish, install on a shared VM, migrate production
databases, or enable real charges from this artifact.

## Implemented

* Existing JM guest mode cards and drop boxes now select an authenticated Core
  project, upload binary media, classify by ffprobe, list owned sources and
  submit a render to the same Core job/attempt authority. Download is the
  verified Core artifact, not a free-form path. The product profile is opt-in;
  old guest and project-only preview behavior stays unchanged.
* Core checks catalogue file/project/account limits before upload and checks
  against the actual byte count in one immediate DB transaction at registration.
  Two concurrent registrations cannot both consume the last byte. Published
  rendered artifacts count toward storage and are checked at settlement.
  The lab transfer limit is deliberately 64 MiB; it is not the commercial
  resumable/multipart maximum. No physical R2 reservation or remote inventory
  is implied. The original files remain intact.
* Trusted interrupted attempt settlement, quota-revalidated owner retry, stale
  attempt fencing, and one local supervisor. It refuses an unreconciled running
  attempt on startup. Worker group shutdown must be proved before releasing
  a lease; no timer-only recovery. Automatic crash/reboot reconciliation and
  Linux service isolation remain to be certified.
* Push whole-second duration normalization removes one excess mux frame while
  keeping the existing Engine's selected interval and crossfade; no edit to
  the pinned Engine or Mixer source. The actual 20s Push has 600 video frames,
  audio and video streams both exactly 20.000000 seconds. The explicit musical
  range was 2--22s; interior correlation 0.999487; measured phase offset 45.125ms
  remains, so this is not a claim of exact sample phase or universal perfect
  audible seam. Test evidence in qa-loop-trim/exact-loop-evidence.json.
* Optional local Stripe Sandbox API over Core auth: Checkout, portal and
  signed event route, provider-reverified entitlement with period start as
  the cycle, Free trial for new unlinked accounts, lifecycle and risk-hold
  logic retained. No browser-set plan or entitlement from success redirect.
  Real Stripe Sandbox catalogue checked 14.99/29.99/49.90 EUR monthly,
  exclusive tax. The real Sandbox webhook remains the existing JM endpoint.
  Provider fixture lifecycle tests pass, not an actual new MAIN payment.
  No production Stripe credentials copied, changed or used; no live charge.
* Existing private R2 EU buckets confirmed read-only, no data written or
  deleted. Live R2 quota reservation, multipart upload, recovery, remote
  persistence and reconciliation are still open in Core.
* Companion candidate 0.6.16; running Mac health reports 0.6.16; 22 static/
  contract tests pass. Native Windows execution and new Core-to-Companion E2E
  remain open, not certified.
* Google project montara-main (Chema account), montara-modular e2-standard-8
  europe-west3-a: TERMINATED. Queried without altering active CLI configuration.
  Domain montara.media exists, zero DNS records. No cloud changes.

## Release gates still open

Full editor session (review, frames, Swap, captions, manual zoom, mix faders,
full session and master) needs a versioned Core recipe/command contract rather
than a second private owner authority. Current browser integration is import,
basic product render and download only. Stripe production registration/tax
verification, actual Sandbox webhook delivery to new isolated MAIN, reliable
queue revalidation against billing during claim, R2 remote accounting and
recovery, production Google login and native Mac/Windows render must be
certified before cloud deployment. Use Secret Manager for restricted keys.
Do not route DNS or move the existing JM webhook before the new server passes.

All artifacts and media are local isolated QA data. No shared MAIN/JM/FER/Core
changes. Candidate package is reproducible source, not production installer.

## Final local evidence

Authenticated Brave/loopback TLS with fixture identity, actual file picker,
actual worker, decoded and SHA-verified download:
- Push, photos + video + M4A: 1080x1920, 20.000 seconds (89.59s test).
- Stage, video + M4A: 1920x1080, 20.000 seconds (79.10s test).
- Mixer, two M4A: MP3, 10.000 seconds (61.60s test).
- Integration/commercial/SDK/remote-accounting unit regressions: 41 passed;
  Core installed wheel: 40 passed + 104 subtests; Companion contract: 22 passed.
- Existing guest UI browser regression passed.
The new browser path does not certify Google OIDC or the full advanced editor.
Source package excludes actual QA media and secrets.
