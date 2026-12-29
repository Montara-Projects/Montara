# Commercial C3 — local UX feedback, 2026-12-29

Changes over C2:
- Muted (clickable) unavailable controls, no appended Upgrade labels.
  First click opens three paid plan cards directly in one dismissible dialog.
  In shot framing, unavailable gestures are stopped before changing values;
  an inline explanatory note links to plans. Starter retains manual framing;
  advanced shot controls appear muted unless Plus/Premium.
- Lightweight top queue text, no bordered queue box; account panel still
  exposes usage, queue details and switching across four independent pilots.
- Montara default online renderer uses corner-only watermark (70% existing
  engine alpha); Free regular export is downscaled without second watermark,
  Free pack receives one 55% corner mark. No centered intro/outro for Montara
  default; user-selected personal logo behavior unchanged.
- Download offers 4K, 1080p and 400px; plan-forbidden qualities are muted.
  Local server validates quality, derives smaller files with audio copied,
  never upscales. 4K only if actual source is 2160px short edge. Native
  Companion result can download its actual resolution; conversion of native
  results and true 4K render still pending certification.
- Existing decimal file limits (audio or video): Free 250MB, Starter 1GB,
  Plus 5GB, Premium 25GB. Real server rejects oversize reservations. Project
  and account limits remain C2. No arbitrary audio-specific restriction.

Validation: Brave on all four profiles; 3-card direct dialog, Escape,
account switch, actual flat-camera component guard (test widget, no full
Frames project), Free download dialog and lock. Queue text checked with
mocked queued status, actual queue unit tests separate. Four actual HTTP
oversize rejections. 34 regression tests. Actual render with two user
videos and song, 16.333s with selected loop; 1080 and 400 real derivatives,
400 Free MP4 retains audio, real pack download endpoint 400 verified,
fake 4K rejected. Previous/local account directories untouched.
Screens: ports 8781 Starter, 8782 Plus, 8783 Premium, 8784 Free.
No production activation. Prior C2 gates (R2 owner ledger, full paid
entitlement enforcement, native Companion and Linux) remain open.
