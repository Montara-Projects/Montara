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
