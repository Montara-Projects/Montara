# LAB-JM · Stage original render quality and timing · 18 Dec 2026

## Observed on the completed native export

- 106 shots, 528.30 s of output. All three mapped camera sources were verified originals; the render manifest reports 106 segments from `original`, zero from a proxy. The final video is H.264 1920×1080 at about 18 Mb/s.
- Export engine: 3,191.76 s; segment rendering: 3,076.68 s, two workers, zero cache hits; final assembly included 99.28 s of muxing and 15.08 s of cadence check. This is the measured cause of the roughly one-hour wait, not transfer of a proxy.
- In the completed export, one 1440×1080 camera reached 6× framing. The cropped source was only about 240×180 pixels before being expanded to 1920×1080. A frame was inspected and is visibly blocky. The live plan has since received more human edits: 74 of 106 shots are now marked manual, including the inspected slot. Preserve those authored values unless the owner reviews a different framing.
- The export chose a Sony reference for colour, but auto lighting cleared the measured positive brightness correction of the darker camera. The reference was selected correctly; the camera match was discarded.
- An isolated, exact native renderer check of two adjacent real shots took 17.78 s and 9.21 s sequentially; starting both together took 42.65 s wall time. This small controlled comparison supports serial rendering for this Mac external volume, but does not predict the full 106-shot result.

## Candidate fixes in the Engine branch

- Automatic camera views now use the registered original's height, keeping at least approximately 720 source pixels even after the fixed-camera motion crop. Saved musician views and manually edited shots retain their authored values; only new automatic decisions receive the limit. Tight analysis crops lose score when an equally good wider view exists.
- Auto-light retains positive per-camera exposure matching and never darkens a brighter camera merely to match a dark reference. Colour profile version is bumped so stale corrected segments are not reused.
- When originals reside under a Mac external volume, segment work is queued by camera and source time to reduce random seeks; final timeline indices and cut order are unchanged. The cache/manifest records the schedule.
- The native adapter uses one render worker for those Mac external originals, preserving the prior two-worker choice elsewhere. Its progress log records the selected concurrency.
- Focused tests pass for the protected human prefix, original-based zoom cap, external read order, and dark-camera matching: 40 Engine tests on Mac, 37 in LAB-JM Linux and three Companion tests. The candidate native renderer produced a two-shot MP4 from verified local originals: 9.467 s, H.264 1920×1080 plus AAC, full decode without errors; one worker and `source_time` recorded. This sample had one camera, so it did not validate inter-camera matching. A full native rerender and visual review have not yet been run.

## Remaining acceptance and Push follow-up

- The existing downloaded MP4 is unchanged. The existing LAB-JM VM was started and the portal/broker now run immutable editor `e712523` and Engine `c9a96b6` bundles. Preflight proof and file hashes passed; services are active; the public unauthenticated editor redirects to Google. Project, edit plan and sync metadata hashes were identical across activation. The paired QA's separate user-data renderer now reports Engine `c9a96b6` on port 47830. The signed application bundle and other Companion remain untouched. Private rollback copies of LAB-JM configuration and project metadata are retained.
- Repeat the same 106-shot native export and record per-phase wall time, segment quality and final decode. The target is 20 minutes; source-time scheduling and the isolated two-shot benchmark are not evidence that the target is met. Check other bottlenecks if the measurement exceeds it.
- Human close crops need a reviewed decision because the owner spent time editing them. No automatic rewrite of the 74 manual shots. The current plan has a manual last shot, so automatic refinement has no untouched tail to update without a separate scoped operation. Automatic solo/instrument association remains conditional on real audio and visual evidence; these changes do not claim universal recognition or artistic acceptance.
- Push should reuse the quality/selection evidence after Stage validation. Its reel selection needs a musically continuous adjustable loop near 30 s, with matching start/end phrasing and no camera synchronization step. Preserve Push's distinct short-form framing and overlays; validate separately before integration.
