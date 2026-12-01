# JM — private media recovery and single Companion check, 01/12/2026

Base deployed: Montara 5c95954, Engine cac3f6e, Mixer f15ff91. Only LAB-JM is in scope.

## Findings and repair
The affected worker accepted project open/status/editor-state and rejected POST wizard/draft with 403. The broker generation and Owner/workspace registry match the private R2 catalogue. Several completed legacy Uploads records reference missing bytes, with no corresponding catalogue entry. The uploads predate the R2 activation. This proves a missing-source condition, not a foreign Owner; it does not establish when or by which operation the old sources disappeared. Current R2 checkpoint removes only readback-verified, catalogued bytes. No evidence establishes deletion by the latest deployment.

Exact size/edge-fingerprint matches were found in the authorized Mac sources/cache, read-only. Recovery restores missing registered paths only, with complete SHA-256 transfer checks, original metadata preserved, no new project, no import endpoint and no render. Each source must be archived and readback-verified in R2. Private per-file evidence stays outside Git.

Workspace Gate distinguishes a structurally validated but absent source (409 private_media_missing) from foreign/unregistered/symlink paths (403). It never allows processing with missing bytes. The error explains the missing source without suggesting reinstalling Companion. With R2 opted in, the gateway rejects absolute paths outside the operator-derived Owner root before cloud I/O (including mapping keys). The first public negative test returned a safe but misleading 503 from the broker; this boundary corrects it to 403 without weakening the worker checks. Reopened Continue retains its project ID; the mixed-session fresh-draft exception remains.

Back to footage worked during the initial live Brave check. The defensive repair guarantees local return even when optional preview/history cleanup fails, invalidates failed-attempt callbacks, keeps selected inputs/identity and never cancels backend work implicitly. The original navigation/history mechanism and tests/e2e_navigation.py were reviewed, including durable recovery 4f6d373/c510aa5 and G01 67f7f35 / merged PR #287; no wholesale historical merge.

The obsolete Companion banner is removed from HTML, CSS, functions, listeners and browser bridge. Existing central connection detection/action is retained; its shared status distinguishes connected, blocked, unverified/unreachable and Engine incompatible. An unreachable transport is not proof of an update requirement. Original-quality export still compares the actual Engine against its recipe; upload capabilities are retained.

## Focused validation before activation
- Mac: 44 Python tests + 22 subtests PASS (workspace gate, browser surface, storage guard, R2 workspace and broker lifecycle).
- Node: 12 tests PASS (bridge, error return, project identity, connection states, banner removal, preview isolation).
- Initial Mac test attempt used a noncanonical /var temporary alias; rerun with TMPDIR=/private/tmp passes. No security relaxation.
- No complete renders or broad E2E performed. Actual restoration, immutable activation and public acceptance are recorded below when completed.

## Rollback
Keep deployed 5c95954/cac3f6e immutable. Close workers only through authenticated Owner/broker idle checks and wait for stopped/cgroup confirmation before activation. Back up SQLite consistently and JM configuration. Change only JM bundle paths; preserve R2, quotas, PrivateNetwork/DynamicUser, host-only credentials and exact JM writable paths. Rollback to 5c95954 remains R2-compatible and retains newly archived sources; never revert to a VM-only runtime.

## Recovery evidence
Four sources required by the saved project restored: **554,197,540 bytes**. Each matched its completed upload record by size/edge fingerprint; transfer SHA-256 and actual R2 readback verified. **252 JSON metadata files byte-identical** through restoration. Other cached copies remain untouched; temporary transfer bundle is not the permanent store.

Immutable preflight found two changed generated .pyc files in the prior bundle; all source files matched. New inventory excludes generated Python cache, and JM processes disable bytecode writes. Linux 44 tests +22 subtests and real isolated launcher boot/close passed before first activation. Public authenticated reopen/audio/review/result succeeded, including result match in R2; first negative cross-owner test exposed the 503 classification fixed above. Final activation evidence follows.
