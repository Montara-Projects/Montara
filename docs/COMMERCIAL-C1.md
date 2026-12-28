# Montara commercial — C1 / Stripe sandbox foundation

This candidate is isolated. It must not be deployed as a live subscription
system. No existing project, Worker, MAIN, FER, Core, or editor quota is changed.

## Approved catalogue (EUR/month)

- Create (starter): 1499 cents.
- Plus (plus): 2999 cents.
- Studio (pro): 4990 cents.
- Divider: private invitation-only tester offer. Price and invite policy are
  undecided, so it is absent from the API and cannot be purchased.

The names are reused from the pre-existing plans prototype. Its free plan and
illustrative usage quotas are not commercial commitments. Tax handling, invoice
requirements and checkout wording must be resolved before production.

## Sandbox operator setup (next step)

1. Create/select a Stripe sandbox for Montara. Create the three recurring monthly
   prices matching the above catalogue; do not create real products in live mode.
2. Configure the Stripe Customer Portal for cancellation and payment-method
   management. Do not enable arbitrary plan switching until the allowed prices
   and proration/usage rules are settled.
3. Obtain sandbox server API credentials and webhook signing secret via the
   Stripe dashboard. Keep them in a private secret store, never Git or chat.
4. Install requirements-commercial.txt in an isolated portal environment.
   Construct StripeSandbox(secret_key, webhook_secret) and Billing(private_db_path,
   provider, {starter: price_id, plus: price_id, pro: price_id}). Pass the resulting
   object as commercial_billing to create_native_owner_api. It is intentionally
   disabled by default and not wired into any running service. Use a separate
   sandbox DB and never share it with a future live adapter.
5. Webhook path: /urano/v1/commercial/webhook; subscribe only to EVENTS in
   commercial.py. HTTPS origin must match the existing trusted Owner origin.
   Stripe checkout redirects to the read-only account status endpoint for C1.
   The final browser billing screen is a separate C2 task.
6. Run real Stripe sandbox checkout with Stripe test cards, 3DS, cancellation,
   renewal and failed-payment scenarios, cross-owner denial and event redelivery.
   Verify the free-standing billing status, not an editor entitlement.
7. Resolve the recovery policy for abandoned attempts and uncertain network
   timeouts (Stripe idempotency keys may expire), payment grace period,
   prorations, invoices, tax, privacy, refunds and quota measurement before
   connecting state to any Engine or enforcing a subscription.

## Architecture

- Existing Google Owner session and CSRF checks; a client passes only a plan ID.
- Sandbox prices validated against the server catalogue and Stripe.
- Stripe Checkout and Customer Portal: Stripe handles card data.
- Persisted customer/checkout idempotency keys; same open checkout is reused.
- Official SDK validates webhook signatures with 300 s tolerance; sandbox events
  only. Events are recorded once. No event or browser redirect grants access.
- C1 reads the current Stripe subscription for status; it does not push durable
  entitlements, reserve render units, or block non-paying existing Owners.
- C2: subscription and invitation screens, migration/entitlement model, durable
  reconciliation and operational monitoring. C3: usage accounting and metering
  with job idempotency, refund on failure, and no extra usage for redownloads.
- C4: production/security/privacy review and billing activation. Preserve
  projects even when a subscription ends. Deploy sandbox only to JM Beta after
  successful real Stripe sandbox acceptance.

## Local verification

Use the isolated Python environment and install the optional dependencies there.
Run:
    python -m pytest -q tests/test_commercial.py tests/test_native_owner_app_assembly.py

The tests use a fake Stripe API for state transitions and the actual Stripe SDK
for signature verification. They do not certify any real Stripe network flow.
