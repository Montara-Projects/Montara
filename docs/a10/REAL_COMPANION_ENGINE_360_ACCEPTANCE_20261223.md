# A10 isolated real Companion export + Engine 360 HTTP acceptance

## Companion actual HTTP export — PASS

- Started independent Companion **0.6.16** on `127.0.0.1:47931`, HOME `../isolated-companion-20261223/home`, pinned Engine `9e0cd5b1389b10e6040ba1fe528dcbaeb1d01808`. No live Companion changes.
- Generated original camera video with FFmpeg (H.264 **1280x720**, 4 seconds), and separate 4-second WAV master. Registered isolated project, submitted real `POST /video-renders` with a pinned Engine recipe, polled actual `GET /video-renders/<id>` to `ready`, downloaded final MP4 via real HTTP file endpoint.
- Export `../isolated-companion-20261223/companion-original-http.mp4`: **8,613,433 bytes**, H.264 **1920x1080** (YouTube preset scales original 1280x720), audio stream present, duration **4.000 s**. Manifest `source_files[0]` points to exact local original, not a proxy. Source preserved. Test log `/private/tmp/a10_companion_real_http_accept4.log`.
- Initial test attempts had **incorrect test assertions**: expected native output 1280x720 instead of YouTube preset 1920x1080, and read the oldest manifest instead of the current render token. Both corrected; final run PASS.
- Companion isolated process stopped after export.

## Engine actual spherical endpoint + Brave — PASS

- Actual Engine A10 `create_app` with registered real 640x320 360° video fixture, served by a real local HTTP server. Brave requested **actual** `/api/v1/wizard/spherical-source-frame?source=...` endpoint, decoded its JPEG, set panorama background, updated view/preview callbacks. **1/1 PASS**, no mocked response.
- Engine's own short 360 media endpoint tests: **3/3 PASS** for 0.04, 1 and 20-second clips; unregistered source returns 404. Logs `/private/tmp/a10_sphere_engine_brave_actual.log`, `/private/tmp/a10_engine_360_actual_endpoint.log`.
- Limitation: complete deployed Owner bridge, remote R2 and real full-size 360 camera footage not included; actual Engine endpoint and Brave image path are certified in isolated local integration.

## Safety

- JM Beta, MAIN, Core, frozen candidate, live Companion port 47820: untouched. No installation. Isolated HTTP port 47931 stopped.
