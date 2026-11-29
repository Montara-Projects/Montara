# JM Captions — restored private composition, 29 November 2026

Scope: Captions only. No Whisper, camera/zoom, Mixer, architecture or MAIN changes.

## Comparison and cause
- JM `web/montara.js` Captions block is byte-for-byte identical to G01 `67f7f35`.
- Current Engine `2afcb039` keeps G04 `f819e7d` captions/model.py and captions/burn.py unchanged; captions/render.py has 10 later additive lines. No Engine rollback or submodule edits.
- The original editor, including the evolution of `7c4aca6`, already has manual text/title, Spread, per-cue timing, drag/resize, font/color/size, effects and composition.
- BOTH the browser bridge and private Stage route classifier omitted `/api/v1/wizard/compose`. The UI's Apply request was denied before reaching the existing Engine renderer.

## Change and security
- Allow only exact GET/POST compose with no query parameters, through existing Owner session, CSRF, workspace, generation and authenticated Unix worker connection.
- POST has a closed bounded text-only schema: cues, timing, words, known styles/fonts/effects/colors and title. No paths, image/video overlays, custom logo, foreign project or arbitrary proxy.
- Existing preview, result and download gateway paths remain unchanged. Engine, editor controls and Companion remain unchanged.

## Actually executed
- Mac: 14 caption contract/negative cases PASS; Node browser bridge regression PASS (including GET/POST, CSRF/generation and forbidden query/method).
- Linux: **31 PASS + 10 subtests PASS** in 18.49 s, including existing Owner gateway regression and real Engine composition/download test.
- Real synthetic base: 3 seconds, vertical 1080×1920. Existing CompositionRunner, HTTP Owner gateway and verified Unix socket; no mocked caption renderer.
- Download: H.264 + AAC, 3.000000 s, 51,529 bytes; full audio/video decode PASS.
- SHA-256: `04983666490c71f19bba61e3799f43e38bd4f0297d02866f333cc7ed7ca87883`.
- Frames inspected: no caption at 0.1 s; white MONTARA CAPTIONS at 0.8 s; orange QA EXPORT at 2.1 s. Pixel checks confirm interval and color changes in the downloaded MP4.
- Stored cue data survives GET; another Owner gets empty own cue state/different own video. Missing/wrong CSRF, stale generation, foreign path payload rejected.
- Test identities are synthetic. This is a focused authenticated gateway→Engine→download integration, not a new Google Login or human Brave E2E.

## Deployment contract / rollback
- Deploy only new immutable JM portal code; retain Engine/Mixer pins, editor assets, worker/broker, sessions and projects.
- Before activation require no active render/ingest or request, back up exact portal drop-in, compare protected service state/PIDs and current project JSON hashes.
- Health must pass; unauthenticated bridge/compose remain inaccessible. On failure restore the backed-up portal drop-in and restart ONLY JM portal.
- Record the installed code SHA and activation evidence in STATUS-JM. Browser needs a hard refresh for the new private bridge; no reimport, reassociation or Companion installation.

## Installed outcome
- Portal code `9a717df63edf2eba48776ff975f77d8950e85103` activated only on LAB-JM 8130; existing editor/worker bundle 8ee1413, Engine 2afcb039 and Mixer f15ff91 retained.
- Health PASS; unauthenticated private bridge and compose return 401. All protected service and worker PIDs unchanged during activation; 44 active-project JSON hashes unchanged.
- Existing VM had been TERMINATED and was started without infrastructure changes; idle shutdown retained. Final observed free disk 2.96 GiB.
- The focused integration uses synthetic Owner sessions, not a new human Google/Brave acceptance. Next check is Apply and Download on the owner's existing base render after a browser hard refresh.
