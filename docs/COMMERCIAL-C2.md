# Montara Commercial C2 — local candidate (2026-12-29)

| Plan | Monthly price | Storage | Push | Stage | Per upload | Per project source selection |
|---|---:|---:|---:|---:|---:|---:|
| Free | EUR 0 | 2 GB | 2 lifetime OR 1 Stage | 1 lifetime OR 2 Push | 250 MB | 1 GB |
| Starter | EUR 14.99 | 50 GB | 4/month | 1/month | 1 GB | 5 GB |
| Plus | EUR 29.99 | 130 GB | 10/month | 4/month | 5 GB | 30 GB |
| Premium | EUR 49.90 | 200 GB | unlimited count, cloud budget not certified | 30/month | 25 GB | 100 GB |
| Developer (hidden) | EUR 0 | 50 GB | as Premium | as Premium | 25 GB | effective 50 GB |

Free: 30 s Push target; selected eight-bar phrases may be shorter, never
longer than 30 s. Horizontal/vertical, Montara mark, 400px short edge,
online only, one Swap per project; no saved advanced framing/captions.
Stage targets max 2/10/20/30 minutes; paid Push max 60 s. Full Mixer in
all paid plans. Starter: Full HD, custom branding, Companion, Swap, zoom,
captions/Whisper. Plus adds motion/keyframes/stabilization/360/lighting.
Premium highest priority and advanced functions subject to certification;
4K is not a certified production promise. Developer has Premium features
and priority with smaller storage allowance.

## Verification on this Mac

- 34 catalogue, local queue, storage and resumable HTTP tests.
- 12 engine tests (locked phrase, invalid ranges, mixed stills).
- 5 Stripe sandbox billing unit tests, no actual charges.
- Real user-provided song and two video files, copied QA project:
  selected 0.929–17.229 s, actual output 16.333333 s (one frame rounding);
  manifest preserves explicit selection, 25ms circular crossfade, 2ms
  edge taper. Decoded MP4 interior correlation 0.998455 against selected
  master compared with 0.043041 for a two-second wrong offset.
- Real photo multipart and M4A resumable upload HTTP 200; oversized
  Free reservation HTTP 413. Local Free server port 8776 verified.
- No change to previous four pilot processes, MAIN, FER, Core, JM or projects.

## Release gates

Local/VM upload quota is opt-in via trusted server config. It accounts for
resident files (including cache and output, conservative), outstanding
resumable reservations, and legacy uploads sharing the allocation lock.
Project source-selection guard checks resident selected media at draft/start;
it is not a complete project lifecycle ledger. Legacy multipart bodies
may be spooled by the upstream HTTP stack before the quota guard.
R2 requires an authoritative owner-scoped reservation ledger including
cold objects, distributed workers, project membership, releases, exports,
and alternate routes. Do not enable this local policy for R2. Paid feature
and Stage duration enforcement still need full end-to-end acceptance.
Local pilot endpoints and account assignments are loopback-only. The
production authenticated owner gateway has not been wired to the new UI,
quota policy, or live Stripe. Linux engine/Companion compatibility must
be recertified with the new Engine commit; do not modify its proof.
Candidate is source overlay for JM Beta integration review, NOT an
install/activation package. No scripts to deploy or activate automatically.
