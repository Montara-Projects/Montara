# Montara Commercial local preview

Open index.html on the Mac. No server, network, payment, customer data or VM required.
Generate snapshot from the commercial catalogue: PYTHONPATH=. python3 tools/commercial-preview/catalogue.py
Tests: node tools/commercial-preview/test_queue.cjs and python tools/commercial-preview/test_browser.py
(Playwright, Brave or installed Chromium).

Screens: public plans (Free + three paid; never Developer), simulated private account,
queue comparison and accelerated preview of waiting, processing, completion and cancellation.
Developer exists solely in simulated account/operator controls.

Provisional scheduling proposal: Studio/Developer 0s, Plus 10s, Create 25s, Free 60s.
These are transparent plan minimums, not artificial claims of server congestion.
Actual capacity wait after eligibility, VM cold start, and pre-existing jobs can delay any plan.
Non-preemptive, FIFO within effective rank, priority aging every 300s. Demo times
(cold startup 45s, Push 35s, Stage 120s) are illustrative, not measured. Comparison
simulates each plan independently against the same scenario; not simultaneous real jobs.
Cancellation never consumes quota, the preview never launches real jobs.

Production gate: integrate verified entitlements and resource admission with durable queue,
atomic reservations, aging/fairness, measured ETA ranges, idempotency, cancellation,
worker leases and independent cloud budget. Avoid starving Free, unbounded Studio
usage, or stopping shared infrastructure. Review minimum delays and user experience
with Chema before implementing actual delays. JM Beta only after tests. No production
changes by this demo.
