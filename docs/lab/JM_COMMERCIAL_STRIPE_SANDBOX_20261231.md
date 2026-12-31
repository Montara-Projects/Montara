# JM commercial Stripe sandbox — candidate 2026-12-31

Scope: sandbox only; no real payments, no production deploy. Existing project,
R2, MAIN, FER, Core and manually assigned beta plans remain untouched.

- Separate Starter (1499 EUR cents), Plus (2999) and Premium (4990) products,
  monthly recurring, tax exclusive, user-confirmed SaaS tax category.
- Sandbox Tax settings active; no confirmed tax registration. Real Stripe
  Tax calculation returned not_collecting; no assertion of tax compliance.
- Sandbox Customer Portal supports payment method and address updates,
  invoices, cancellation at period end, upgrade proration, downgrade at end
  of period. No live account modifications.
- Actual Stripe sandbox Checkout session created successfully (open,
  unpaid, automatic_tax enabled), unlinked QA customer, no entitlement change.
- Webhook registered on JM sandbox only with 12 exact events; public route
  was HTTP 404 before credential/config activation. Not yet delivery-certified.
- SDK 17.2.0 / API 2026-12-16.endive staged and focal tests run with that SDK.
- Authoritative billing state refreshed after signed events, deduplication
  and bounded 60-second cache. Related risk events hold entitlement for
  operator review; no media removed. Explicit operator grants take precedence.
  Customers with a billing link and no verified paid subscription get Free;
  unlinked legacy accounts remain unchanged, a separate new-user rollout is
  required. Subscription period credits and risk adjudication still require
  full sandbox acceptance. R2 uses existing Owner namespace and byte checks;
  no bucket is created or deleted per subscription.
- 40 focal Python tests, including signed-event verification, lifecycle,
  risk hold, gateway quota enforcement, manual Developer protection; no Linux
  full E2E journey, no authenticated hosted Checkout payment yet.

Deployment prerequisites: dedicated sandbox restricted key, endpoint signing
secret (never in chat/source/logs), dedicated JM config or Secret Manager
access, check storage/active work and rollback, SDK pinned with the candidate;
verify webhook public signature errors before starting real test checkout.
Use the existing isolated JM path and no other portal. Full test payment,
renewal (test clock if supported), failed payment, change, cancellation and
risk resolution must be demonstrated before requesting live go-ahead.
