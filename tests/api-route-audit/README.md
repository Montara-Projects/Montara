# LAB-JM API route correspondence

This is a control-plane regression, not a render or browser E2E acceptance.

```
npm ci --ignore-scripts --prefix tests/api-route-audit
python -m pytest -q tests/test_jm_api_route_correspondence.py
node tests/test_native_owner_browser_bridge.cjs
```

`inventory.cjs` parses all top-level `web/*.js` with Acorn. It extracts calls to
api/fetch/workRequest/sessionRequest/showPatch, XHR.open, Companion call(), and
media src/href/Audio assignments. It does not execute conditional UI paths or
prove response-produced URLs. Those dynamic producers are explicitly pending.

`reviewed.json` records each call site, method and URL pattern. Representative
URLs exercise the **actual** browser classifier and four Python classifiers;
Owner-only Companion version metadata is accounted for separately. A changed
or new call site contract fails until reviewed. Line numbers are informational.
Never regenerate this ledger blindly to make a failure pass. A pending entry
is not permission to enable a route or evidence that a feature works.

The tests separately exercise method/query rejection and 4 timeline enums.
The Linux authenticated gateway suite uses real sessions, CSRF, Owner registry,
broker admission, Unix socket verification and two isolated fixture workers.
Its Show handlers return owner-tagged JSON: this tests transport/isolation,
not Show generation. `verify_worker.py <worker-montara> <engine>` independently
checks actual installed handler registrations without importing or starting apps.

Every new source/path-bearing operation needs the matching private worker guard,
request limits/schema, response MIME/limits and authenticated media transport.
A JSON/fetch allowlist entry alone does not fix native audio/video/src/download.
