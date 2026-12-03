# LAB-JM — Block D: native-recipe compatibility failure

Date: 2026-12-03. Scope: the existing Insel Stage project, 15 saved shots.
No imports, synchronization, player/UI changes or Companion installation.

## Reproduction and root cause

Authenticated public `GET /api/v1/edit/native-recipe` with the real registered
project parameter returned **500 in 3.914 s**. The Engine handler succeeded, but
Montara's `app.py` response hook called `native_renderer_revision` and rejected
the protected native recipe digest.

The worker actually runs **Python 3.11.18**. The protected proof was generated
with **Python 3.12.3**. Both read the same 126 renderer core source files and the
same recipe implementation. Python 3.12 adds the empty `type_params=[]` field to
definition AST nodes; Python 3.11 omits it. Consequently the old `ast.dump` hash
was different despite identical renderer sources:

- Existing approved recipe proof: `6c5c80994a045d6d0c708f1943c939a491b4903b44964a8f8045c051cc39a739`.
- Old worker calculation: `d95dc32bbb632932b483aae7b1981230cecb65543aaaa71895fc13aa4becb6b6`.

The actual Python 3.11 executable reproduced the mismatch; Python 3.12 passed
against the same protected bundle. This was not a different Companion renderer.
Companion **0.6.16** returns **5e8e4f3** when queried with the exact LAB-JM origin.
An originless query selects its separate default renderer and is not evidence
of the LAB-JM profile. No profile was modified.

## Minimal correction and security

Commit **19b7c9855a2af81900f6900b12ce1a375c556d6f** changes only
`renderer_compatibility.py` and its regression tests. `recipe_digest` adds the
missing empty definition field in the local Python 3.11 AST so it serializes
using the already-approved Python 3.12 schema.

The protected proof file, its hash, all 126 core hashes, renderer/source code,
server revision comparison and proof ownership/write-permission checks are
unchanged. No comparison is skipped and no compatibility range is introduced.
Changing recipe contents or adding/changing a core file remains rejected.
The build verifies `web/` and `app.py` byte-identically against 25a4726; Engine
83e7088, Mixer f15ff91 and the installed Companion remain unchanged.

## Executed tests

| Check | Result |
|---|---|
| New digest regression against old code in real Python 3.11 | RED, expected failure |
| Compatibility suite, real Python 3.11.18 | 4/4 PASS |
| Compatibility suite, real Python 3.12.3 | 4/4 PASS |
| Existing protected proof, both real interpreters | PASS, both return exact 5e8e4f3 |
| Existing authenticated gateway native export/renderer tests, Python 3.11 | 2/2 PASS; 18 unrelated cases deselected |
| Candidate manifest/file hashes, both real interpreters | PASS |
| Git whitespace check | PASS |

Tests use existing dependencies. Nothing was installed globally or in another lab.

## Deployment and public verification

Immutable JM bundle **19b7c98** was activated after authenticated Owner closure
of generation **29**, broker confirmation and consistent SQLite/configuration
backups. New worker generation **30** uses the candidate with
**DynamicUser=yes / PrivateNetwork=yes**. Other service states/PIDs remained
unchanged. R2-compatible rollback preserves bundle **25a4726 / Engine83e7088**;
no rollback to a pre-R2 release.

Public authenticated recipe verification after recovery:
**HTTP200 in 3.936 s**, **15 segments / 2 sources**, renderer **5e8e4f3**, server
Engine **83e7088**. All six protected project/edit metadata hashes and all
**60 Push metadata hashes** stayed identical. Both associated local originals
returned **HTTP200 from Companion `/locate`** under the LAB-JM origin.

## Block D continuation, not yet certification

The recipe blocker is fixed and deployed. A final native MP4 has **not** been
certified by this repair. The browser-control tool previously refused access to
the current browser URL; no alternate UI automation or browser-policy workaround
was used. The owner was asked to reload JM, reopen the existing Insel project
and press **Frames → Render video**, retaining its original associations.

Next: observe the real Companion job, verify actual local source paths against
the approved identities, complete the native render, download in Brave and fully
decode/probe the MP4. Then verify R2 retention and cold download with identical
SHA-256 and unchanged edit. Do not declare those steps PASS until executed.
No block E, no Push/Dr Acid modifications, no MAIN/FER/staging236/Core changes.
