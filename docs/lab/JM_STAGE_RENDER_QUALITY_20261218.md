# LAB-JM · Stage original render quality and timing · 18 Dec 2026

## Observed on the completed native export

- 106 shots, 528.30 s of output. All three mapped camera sources were verified originals; the render manifest reports 106 segments from `original`, zero from a proxy. The final video is H.264 1920×1080 at about 18 Mb/s.
- Export engine: 3,191.76 s; segment rendering: 3,076.68 s, two workers, zero cache hits; final assembly included 99.28 s of muxing and 15.08 s of cadence check. This is the measured cause of the roughly one-hour wait, not transfer of a proxy.
- One 1440×1080 camera reaches 6× automatic framing. The cropped source is only about 240×180 pixels before being expanded to 1920×1080. A frame from that shot was inspected and is visibly blocky. The authored first 71 shots also contain close crops; they must not be silently rewritten.
- The export chose a Sony reference for colour, but auto lighting cleared the measured positive brightness correction of the darker camera. The reference was selected correctly; the camera match was discarded.
- An isolated, exact native renderer check of two adjacent real shots took 17.78 s and 9.21 s sequentially; starting both together took 42.65 s wall time. This small controlled comparison supports serial rendering for this Mac external volume, but does not predict the full 106-shot result.

## Candidate fixes in the Engine branch

- Automatic camera views now use the registered original's height, keeping at least approximately 720 source pixels even after the fixed-camera motion crop. Saved musician views and manually edited shots retain their authored values; only new automatic decisions receive the limit. Tight analysis crops lose score when an equally good wider view exists.
- Auto-light retains positive per-camera exposure matching and never darkens a brighter camera merely to match a dark reference. Colour profile version is bumped so stale corrected segments are not reused.
- When originals reside under a Mac external volume, segment work is queued by camera and source time to reduce random seeks; final timeline indices and cut order are unchanged. The cache/manifest records the schedule.
- The native adapter uses one render worker for those Mac external originals, preserving the prior two-worker choice elsewhere. Its progress log records the selected concurrency.
- Focused tests pass for the protected human prefix, original-based zoom cap, external read order, and dark-camera matching. A full native rerender and visual review have not yet been run on this candidate.

## Remaining acceptance and Push follow-up

- The existing downloaded MP4 is unchanged. The new Engine revision requires a compatible native renderer profile and matching portal proof before it can render this saved edit. LAB-JM VM was found stopped during this review; no portal, worker, Companion profile, project, or installer was changed.
- Repeat the same 106-shot native export after activation and record per-phase wall time, segment quality and final decode. The target is 20 minutes; source-time scheduling alone is not evidence that the target is met. Check other bottlenecks if the measurement exceeds it.
- Human close crops need a separate reviewed decision because the owner spent time editing them. No automatic rewrite of those 71 shots. Automatic solo/instrument association remains conditional on real audio and visual evidence; these changes do not claim universal recognition or artistic acceptance.
- Push should reuse the quality/selection evidence after Stage validation. Its reel selection needs a musically continuous adjustable loop near 30 s, with matching start/end phrasing and no camera synchronization step. Preserve Push's distinct short-form framing and overlays; validate separately before integration.
