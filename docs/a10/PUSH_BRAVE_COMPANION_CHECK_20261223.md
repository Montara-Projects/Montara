# A10 Push / Brave / Companion — isolated acceptance

- Brave headless (actual Brave binary): **PASS**, form selects two real generated PNG photos and a real 24s WAV, enables 2–4s voice loop, POST multipart through Flask and returns an editable Push pack.
- Actual ffmpeg export: **PASS**, H.264 vertical 720x1280, audio track present, decoded sample from photo 1 red and photo 2 blue. This is a decoded-frame content check, **not a manual human visual review**.
- `tests/test_push_photo_story.py`: 5 tests including real export and upload, run individually; original 31-test Push suite previously passed, not rerun after this final addition.
- Companion `http://127.0.0.1:47820/health`: HTTP 200, v0.6.16, `ffmpeg:true`, `busy:false`, mixer `f15ff91c...`, adapter `ecba627...`, video Engine `9af275b...`.
- **Compatibility blocker:** A10 pinned Engine is `9e0cd5b...`, but live Companion reports `9af275b...`. No change to running Companion. Browser loopback permission and full-session actual operation remain unverified.
- 360: request path passes through native Owner's strict upload-path filter; UI retry test passed previously, but no actual 360 media loaded in this run.
- JM Beta, MAIN and Core: untouched. Frozen deployment candidate: unchanged. No installation authorized.
