# JM Push — private Read lyrics, 29 November 2026

## Scope and historical comparison
- Preserves Captions gateway `9a717df`; no Engine, Mixer, zoom, MAIN, Companion or architectural change.
- G04 `f819e7d` already used the POST Auto Read/status endpoints. `9c989ad` carried Whisper options into the wizard, not a separate recognizer to recreate.
- Current Engine `2afcb039` retains AutoReadRunner/transcribe_sources, warm model reuse and word timestamps. Push already uses task=transcribe and vad_filter=False; no redundant VAD-off fallback was added.
- The private browser bridge and Stage route classifier omitted both recognition endpoints. Existing faster-whisper 1.2.1 / ctranslate2 4.8.4 dependencies work; torch is absent and not required for that backend.
- Model small existed in technical JM cache but was inaccessible to DynamicUser workers because ProtectHome=yes. Do not relax ProtectHome or copy libraries globally.

## Changes
- Exact POST `/api/v1/captions/auto-read` and GET `/api/v1/captions/auto-read/status`, no arbitrary query or source path, retain Owner/CSRF/workspace/generation/socket checks.
- POST accepts only an explicit installed model; default approved list is small. Unknown/medium/large models are rejected before inference/download. Status reports the operator-approved installed list.
- Frontend tries installed models only. Reject empty/marker/tiny/repetitive/invalid-time outputs before replacing captions. Six words/three distinct words plus a minimum temporal span is a conservative sufficiency guard, not a word-accuracy score.
- Drop invalid/zero-duration word timings before sending cue data to the preserved Captions composer. Keep segment times and valid word timings.
- Provision one root-owned, read-only cached small model for existing JM owner roots using private cache links. No secrets, new resources or paid APIs; no protections disabled. A future newly provisioned owner needs the same model-cache enrollment before enabling recognition.

## Executed evidence
- Authorized real source supplied earlier by the owner: 20 s excerpt beginning at original second 9, derived without modifying the MP4. No synthetic speech.
- Actual Engine POST/status direct check: small, 4 cues / 38 words, 20 s media; 10.60 s cold inference.
- Repeated through actual Owner session/CSRF/generation/verified Unix gateway and real Engine: PASS in 7.33 s. Cue intervals [0,5.10], [5.98,10.82], [10.82,14.26], [15.02,19.64]. Word timestamps valid.
- Existing cue_track bytes unchanged; second Owner gets idle instead of first Owner's result; wrong CSRF, foreign paths and stale generation denied. Medium/large requests rejected without download.
- Linux gateway/Captions regressions: 30 PASS + 10 subtests PASS, 11.49 s. Node bridge PASS; 9 lyric-quality cases plus preservation and installed-model-selection checks PASS.
- Full recognized text and input fragment stay in private evidence, never GitHub. Input WAV SHA-256: c833f072efb3b23377409449fd2c559f196b59dd9624b6c8107f543e9918fd89.
- No ground-truth lyric supplied: accuracy of every recognized word and full-song/human Brave acceptance remain unverified. This is a real-song functional test, not a claim of perfect sung-speech recognition.

## Deployment / continuation
- Only immutable JM portal/editor assets and approved local model cache may change. Engine/worker/broker and existing project/caption data remain intact.
- Back up current JM portal drop-in and its release env; require idle workers and no active portal transfer; verify unchanged protected service/PIDs and project JSON hashes afterward.
- Rollback restores those two JM configuration files and restarts only JM portal after idle checks; existing small-model cache can remain as reusable data.
- Current project: hard refresh JM, open Push Captions and choose Read lyrics. Review automatic words/times before Apply. If insufficient, captions remain unchanged and manual Text/Spread stays available.

## Installed outcome
- Portal and frontend `ae504a1dd06947b90782c9a476087efc7e758b27` activated only in JM. Captions `9a717df` retained; existing worker bundle 8ee1413, Engine 2afcb039 and Mixer f15ff91 unchanged.
- Small cache: 486,212,372 bytes, original cached model.bin SHA-256 verified; one root-owned read-only copy, private links for the two existing JM Owner data roots. Future Owner enrollment is not certified by this deployment.
- Health and unauthenticated-denial checks PASS. Protected service/worker PIDs and 44 active-project JSON hashes unchanged. Free space observed 2.32 GiB.
- Read lyrics after a hard refresh uses the deployed installed-model list and sufficiency guard. Human accuracy check remains the next step; no claim of perfect lyrics or complete-song transcription.
