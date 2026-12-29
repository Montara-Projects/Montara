# Montara commercial C1 — local acceptance only

This launcher uses the existing JM Flask application and original web interface,
with pinned Engine and Mixer. It adds a local account panel and a shared SQLite
render admission queue. It must bind only to loopback. Configuration and project
data live outside the repository; each alias has an independent data root.

## Acceptance profiles
Studio: minimum zero seconds; Plus: 10s; Create: 25s; Free: 60s.
A single render slot is shared, with priority among eligible jobs and aging
every five minutes. Running jobs are not preempted. UI shows the minimum and
waiting/running state, and cancellation of queued work. Quotas count completed
productions on covered paths in this local pilot, not actual billing periods.

Run serve.py --config /private/path/config.json --account <alias> with the
JM Python environment, once per alias. Config shape: {"accounts":{"a":
{"name":"Local alias","plan":"starter","port":8771}}}. Other plan ids:
plus, pro, free. Use distinct loopback ports. No public deployment.

## Production gates not yet satisfied
- Local aliases are not OAuth identities and do not enforce production access
  or payment. Stripe and R2 are not connected by this launcher.
- Storage quotas and the complete feature/quality matrix are not enforced.
- Push pack exports and normal wizard review/render are intercepted; other
  routes, automatic rendering and Companion are not yet covered.
- Free normal editor export is blocked pending verified resolution/watermark
  handling. Free pack watermark path still requires end-to-end certification.
- Queue admission is local, one slot, and has no production crash recovery,
  distributed worker scheduling, or VM wake/sleep integration.
- Full real browser workflow, export, mixed project and concurrency acceptance
  must be completed before release; local queue unit tests alone are not proof.
- No changes to existing JM deployment, MAIN, FER, Core or user projects.

Do not ship this as a production entitlement or billing system.

## Free review follow-up (2026-12-29)

Proposed acceptance policy: two Push exports OR one Stage for the lifetime
trial, not monthly recurring credits; fixed 30-second Push target, vertical
and horizontal only, Montara branding, no custom logo or no-brand mode.
One successful Swap per project. Inspect/preview shot edits but do not save
advanced changes. Captions, native Companion exports and HD are paid.
Export adaptation is isolated to Free: produce an actual server MP4 with
400-pixel short edge, audio, and Montara mark before publishing the result.
No production rollout. The normal Engine still renders its intermediate
at native quality; a future low-cost worker profile should reduce dimensions
at source. The first full real-project test hit an existing frame-probe timeout;
retry with longer local metadata verification. Real-media conversion test
produced 400x712 MP4 with audio. Trial limits are not a production security
boundary; alternate asset endpoints, upload quotas, Stage length and all
project-recovery paths still need explicit acceptance.

Next product decision: labels Free / Starter / Plus / Premium, keep existing
internal plan IDs and billing identifiers. Hidden Developer unchanged.
Next music fix (all plans): replace Automatic loop reset with beat/downbeat
analysis of the actual selected master, estimated 8-bar phrase markers and
click-to-select start/end. Show confidence, actual duration and preview;
no guessed grid when analysis fails. Confirm the engine respects selected
boundaries and circular audio seam, separate from target duration. Do not
present 8-bar groups as exact 30 seconds when the tempo differs.

## Local browser follow-up — 2026-12-29

- Isolated Brave review: repeated contextual upgrade dialogs; click outside
  and Escape dismiss; dedicated four-plan page; first successful Swap accepted
  and second blocked; actual Play Preview playback. Free render previously
  verified at 400x712 with audio.
- Real master (342.8 seconds): 20 estimated eight-bar groups; browser selected
  a 0.929–17.229 second interval and set the manual range. This certifies the
  selector interaction, not the final rendered audio seam or exact downstream
  smart-loop boundaries.
- Python/JavaScript syntax and git diff checks passed. All four local pilot
  accounts restarted while idle (8771–8774), responded HTTP 200, and the two
  existing review states persisted. No VM deployment or payment activation.
- Pending: authoritative upload/storage limits (including resumable uploads,
  reservations and recovery), full subscription matrix and enforcement,
  exact selected-loop export acceptance and Linux end-to-end certification.
