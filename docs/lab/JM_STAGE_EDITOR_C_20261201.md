# LAB-JM — Stage editor, block C — 2026-12-01

## Scope and baseline

A/B were accepted by the owner. No new import, synchronization or full render.
Baseline Montara `7c2b637`, Engine `5e8e4f3`, Mixer `f15ff91`.
Work is on the existing Stage acceptance project. Push's Dr Acid baseline stays protected.

## Reproduced issues and targeted corrections

- The real shot response offers **132 camera/view choices**, while Browser Bridge,
  gateway and Workspace Gate limited choices to 99. All private layers now permit
  bounded indices 0–4095; the Engine still validates the actual choice, Owner-local
  project, revision, coverage and registered source. Invalid indices remain denied.
- Saved musician views could be displayed but `selected_musician_view` was missing
  from the private write contract. It is now explicitly admitted to the existing route.
- A 3 s hover preview stretched its timeline marker over the entire 9.3 s shot.
  Playback now uses elapsed seconds. Full-shot previews use the same renderer,
  separately keyed cache and protected route, bounded to 30 s per shot.
- Wide authored POVs could be clamped to 120° and changed to normal projection when
  panned. Existing canonical projection bounds are retained, as are decimal angles.
- Keyframe authoring reuses the historical `recorded_move` / `core.camera_moves`
  format and existing export sampler. It is shot-local, revision checked, bounded
  to 32 finite keyframes, and validates start/end/time order and turn velocity.
- The frame-selection timeline is larger. Stage review uses existing protected
  previews and the master song; buffering/errors remain visible.

## Companion compatibility and rollback

Server editor Engine `c013f79` descends from `5e8e4f3`. No native renderer source
changed: the immutable build verifies every Python core file except review
previews, and the exact native-recipe AST, against `5e8e4f3`. A protected manifest
records the server revision and exact native renderer revision separately.
The Companion target remains **5e8e4f3**. Missing proof keeps exact-Engine checking;
invalid proof fails closed. No Companion installation/profile change.
Rollback retains the previous R2-compatible Montara/Engine bundles and consistent
metadata/configuration backups. No rollback to a pre-R2 release.

## Tests already executed

- Mac Engine: **40 PASS**, including real FFmpeg full-shot video/master audio,
  curve persistence/reopen, one-shot isolation and wide POV preservation.
- Mac private access/storage tests: **50 PASS + 22 subtests**.
- Mac JavaScript/bridge/framing/shot-isolation tests: **17 PASS**.
- Linux immutable bundle: private access/R2 **88 PASS + 52 subtests**;
  Engine **40 PASS**. No installed browser or full concert render on the VM.

## Real Brave edits before activation

- First 360 shot saved: only shot 0 changed; other 14 identical, sync-map SHA unchanged.
- Swap on shot 2 selected the conventional camera.
- Conventional shot 5: zoom and independent horizontal/vertical controls saved.
- Cut 1 moved from 174.833 to 175.333 s; adjacent shots share the new boundary,
  total montage length unchanged. Mouse dragging still requires final verification.
- Authenticated public API warm Edit read: **3.415 s** total,
  Engine **52.4 ms**, Owner layer **3058.9 ms**. Review read **2.998 s** total,
  Engine **111.8 ms**. These are API measurements, not claimed UI click latency.

## Runtime acceptance

In progress. Do not interpret the targeted tests or candidate as completed block C.
Pending: runtime activation/version proof, full-shot/continuous playback in real
Brave, high-index POV selection, keyframes and named POV save, broker-safe cold
reopen from R2, protected Push metadata comparison and final timings.

### Activation safeguard observed

The first activation was rolled back automatically: an extra native-renderer field
in the operator-generated JM manifest was correctly rejected by its strict schema.
No manifest validation was relaxed. The native proof stays in its separate protected
Engine artifact; the original JM manifest retains exactly its existing six keys.
The next candidate must pass the broker's actual `verify_pinned_chema_manifest`
and `verify_jm_bundle_files` checks before activation, in addition to tests.
