# Commercial C1 — catalogue and low-cost pilot

2026-12-28. Supersedes the old illustrative unit balances and proposed storage
quotas for future public plans only. See #328 and #325. Existing Stripe C1 sandbox
and Owner application remain opt-in; no actual account permissions enforced.

## Catalogue

Source of truth: urano/commercial_catalog.py (version 2026-12-28-c1).
Three paid monthly plans (1499/2999/4990 EUR cents), Free lifetime trial (two
30-second Push reels OR one 2-minute Stage), and private Developer (no payment).
Storage GB decimal 2 temporary / 50 / 130 / 200 / 50. Published push/stage counts
4/1, 10/4, fair-use unlimited/30; Developer Studio capabilities except storage
and experimental capability. Mixer full for all paid and Developer.
Public sandbox catalogue exposes three paid plans plus separate trial; Developer
is never public and cannot be purchased. Fair-use cloud compute is not unlimited.
Upload/file/project/member limits provisional pending tests; cloud budget
certification explicitly false. No Show or external AI promise until validated.

C1 predicates are not authorization. C2/C3 must bind verified Owner identity,
workspace roles, Stripe paid status and invite grants to actual entitlements,
with durable atomic counters (success, reservation, release), period rollover,
quota reservation and recovery. Free trial lifetime and expiry proposed 7 days;
Studio remote budget separately metered. Never accept a plan specified by the
browser as a grant. Existing users/projects and legacy quotas remain unchanged.

## Six-month conservative planning hypothesis (not a forecast)
Assume outreach via the founders' musician network, demonstrations, and roughly
EUR 50/month marketing (not authorized spend). Qualified visits 200/350/500/
650/800/1000, registration 10%, 40% of registered complete trial, 15% of those
convert to paying users (about 0.6% visits), rounded new customers 1/2/3/4/5/6;
churn/rounding net 1/3/6/9/13/18 subscribers at end of month. Zero sales is
possible. Typical target range M3 3–8, M6 10–25; not a measured funnel.
Track unique visits, registrations, first successful export, paid conversions,
churn, activation time, support and cost per acquisition. Review after 30 days.
Do not launch advertising until approval and checkout certification.

## Public availability with demand-driven compute (C4/C5 requirement)
- Static public site, sign-in, billing webhook, metadata/access policy, durable
  queue and control plane outside heavyweight render VM. Start with small
  managed on-demand endpoint; Cloud Run min instances zero is an option.
- Anonymous visits, bots, polling, download from R2, checkout and sign-in do
  NOT start the expensive VM. Authenticated accepted render/analysis that
  cannot execute locally triggers a least-privilege start request only.
- Queue durable before waking; single start/stop lease, idempotency key,
  bounded wake timeout, readiness check; notify user while warming.
- Idle countdown proposed 10–15 minutes after no active jobs/reservations and
  no pending work; drain/flush metadata and artifacts, recheck atomic admission
  lock, stop only isolated render worker. Do not stop shared MAIN/FER/JM
  services or other tenants. Separate operator presence from render leases.
- Keep projects/private R2, checkout and public page available while worker
  off. Authenticated owner sees only own session; admin aggregate counts
  active users, queued/running jobs and cost, no personal customer data.
- Budgets/caps and alerts, rate-limits, abuse protection, per-tenant job queue,
  one worker capacity measured before increasing. Cold start, retry and
  server restart acceptance on scratch, no live deployment.
- Stopped VM has no VM usage charge, but disk, public static IP if any and
  storage/metadata can still cost. Compute reference 0.35 EUR/h planning;
  hypothetical 15/25/40/55/75/100 billable machine hours per month (including
  warm-up/idle tails), fixed envelope 35 EUR/month for storage-independent
  control plane/disk etc, not invoices. No guarantees until measurements.
- Current shared VM must not be stopped automatically by this controller.
  Isolated worker and compatible Core executor contract required (#415).

References:
https://docs.cloud.google.com/compute/docs/reference/rest/v1/instances/stop
https://docs.cloud.google.com/run/docs/about-instance-autoscaling

## Validation
Run tests/test_commercial_catalog.py tests/test_commercial.py
tests/test_native_owner_app_assembly.py. C1 local only; no production
subscriptions, no cloud credentials, no deployment.
