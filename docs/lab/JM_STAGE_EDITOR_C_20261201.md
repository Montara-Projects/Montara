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

### Real runtime follow-up

- `92acce0` / Engine API `c013f79` activated after the exact broker/runtime
  preflight. Protected services unchanged; 35.42 GiB free at activation.
- Broker confirmed generation 18 stopped; **zero managed audiovisual files**
  remained locally before reopening in Brave. Generation **19** restored Stage;
  every compared edit artifact stayed byte-identical, including sync offsets.
- Real Brave exposed an initial-play `AbortError` in continuous review. Regression
  test now covers video-before-audio, buffering recovery, next-shot transition and
  resource cleanup; 18 JS tests PASS with the fix.
- Real UI keyframes exposed floating-point `9.8 > 9.799999999999…`. Engine
  `83e7088` accepts only a 10 µs endpoint tolerance and retains wide projection
  bounds. 24 focused editing/keyframe tests PASS. Invalid real edits left the plan
  untouched; no error was hidden.
- The central Owner version endpoint bypassed the worker's version endpoint and
  still returned the API SHA. Its target is now derived from the same protected
  renderer proof; an actual gateway regression verifies valid proof and denial
  after renderer modification. No wildcard compatibility or profile substitution.
- Repeated hydration reference scans now cache compact JSON references by exact
  Owner path, inode, size, mtime and ctime, with bounded 8 MiB retention. The
  independent primary-source check and all path/receipt guards still execute.
  Replacement/edits invalidate the cache; cross-Owner prefixes do not share data.
  43 Mac storage/IPC/compatibility tests PASS.

### Transition regression (continued 2026-12-02)

The real second-shot MP4 returned HTTP 200 (191,289 bytes) and passed full video
and audio decoding. A queued audio `timeupdate` after pause/seek could still call
`playAt` while loading or after Stop, leaving a false “Preparing shot…” state.
The same regression test is **RED against b517bf4** (`Pause edit` after Stop),
**GREEN with the fix**. Time/ended callbacks now require an active, settled
transport; metadata/error listeners precede source selection, explicit load and
ready-state inspection. Pending loads are cancelled on selection/Stop/cleanup.
Real Brave verification of this final transition change remains mandatory.


### User-observed flicker — continuous review FAIL

The owner observed rapid image flicker in real Brave; still screenshots and the
previous mocked transport regression were insufficient. The transport was paused
immediately and is quarantined OFF by default, with no player/audio/network
created by the control. Existing per-shot previews, editor, saved keyframes, POVs
and R2 data are retained. No automatic playback acceptance is claimed.
The full Stage block stays incomplete until a real-media transport test and
foreground Brave observation pass without oscillation.

### Private-master startup regression demonstrated — 2026-12-02

Quarantine `843a3fe` is deployed. In the owner's normal Brave window, the saved
Stage project reopened with all 15 shots and the continuous control absent.
Three consecutive screenshots showed the stable Frames view. This certifies
containment only, not continuous playback. Generation 22 is running; all four
saved edit artifacts match the pre-deployment hashes. The 60 protected Push
metadata hashes also remain identical. Available disk: 34.28 GiB.

Candidate **`161ed26`** corrects a demonstrated startup race: the private bridge
resolves the master audio asynchronously, but the video previously started
before master metadata arrived. When the audio became ready, the drift correction
rewound the video. Playback now waits for master metadata, preserves Stop while
waiting, surfaces load errors and avoids correcting against paused/seeking clocks.
The public quarantine remains OFF by default. Candidate is committed, not activated.

Evidence uses installed Brave in a fresh headless profile, the **actual Owner
browser bridge**, two existing real Stage preview MP4s and an aligned AAC excerpt.
Only the HTTP session/ensure responses and network delays are isolated test fixtures;
this is not a new Google acceptance or a real public-gateway playback PASS.
The fixture is private and is deliberately not committed to the public repository.
No new import, synchronization, full render or Companion change was performed.

- Prior source with 8 s private-audio delay: **FAIL**, 121 samples of video playing
  before master metadata; backward jump **5.979404 → 0.00985 s**.
- Corrected source, same real media/bridge and 8 s delay: **PASS**, zero premature
  samples, zero backward jumps, two video loads, second shot played past 8.13 s,
  no JavaScript errors. A separate 5 s delay run also passed both shots.
- Targeted JavaScript/private-bridge/editor tests: **9 PASS**. Three startup
  regression cases are RED against `843a3fe`, GREEN against the candidate.
- Driver syntax and Git whitespace checks: PASS. Saved images from the isolated
  test were inspected; event/clock sampling is every 50 ms, not just screenshots.

Reproduce with private fixtures:

```sh
python tests/e2e_stage_review_transport.py --media-dir <private-fixture-dir> \
  --output <new-private-evidence-dir> --owner-bridge --audio-delay 8 --video-delay .5
node --test tests/stage-continuous-review.test.cjs tests/test_native_owner_browser_bridge.cjs tests/music-shot*.test.cjs
```

Next: verify the corrected transport in foreground Brave against the authenticated
public JM gateway before enabling it by default. The isolated race explains a
real backward jump; it does **not** prove that every reported oscillation has the
same cause. Keep block C open. Also pending: native cut drag acceptance, keyframe
numeric-input precision on non-tenth endpoints and final full-state recovery.
Do not repeat accepted A/B or begin block D.

### Authenticated foreground Brave failure resolved at the boundary selector

On the existing project, candidate 8019cb2 (including 161ed26) was enabled only
in the current authenticated Brave tab through its existing runtime flag. No
synthetic authentication, substitute backend or local media fixture was used.
The live request trace returned HTTP 200 for full-shot previews 0, 1 and 2.
The player nevertheless repeatedly returned to shot 2 rather than displaying 3.

The actual numeric clock contract was:
- shot 1 end: 175.333333; shot 2 start: 175.33333333333334;
- shot 2 end: 183.46666733333333; shot 3 start: 183.466667.

`findIndex(start <= time < end)` selected shot 2 again when asked to begin shot 3,
because the serialized ranges overlap by 0.333 microseconds. It repeatedly loaded
the previous clip at its end. The real trace contains 2,492 samples, including
1,839 from preview 1 and none from preview 2 despite that request succeeding.
The recording was stopped immediately after the diagnosis. This is separate from
the private-master startup race; the earlier two-shot fixture could not cover a
transition from the second shot into a third overlapping interval.

Correction **deb62bd** advances natural transitions using the exact next shot
index and compares frame ticks for user seeks. It does not rewrite the plan,
source associations, camera IDs, cuts or synchronization offsets. The player box
also retains a stable aspect ratio while replacing the video resource.
Regression is RED against 8019cb2 (incorrect offset 8.133333666666658 instead of
0), GREEN with the fix. Sixteen targeted JS/bridge/editor tests passed.

After the VM's overnight automatic shutdown, the existing instance was started
without configuration/resource changes. JM alone was activated with deb62bd,
Engine API 83e7088 / native renderer 5e8e4f3 / Mixer f15ff91. Broker confirmed
safe generation-24 closure; all four edit artifacts remained identical. New
worker generation 25 retains DynamicUser=yes and PrivateNetwork=yes; broker
512 MiB, CPU 200%, TasksMax 128 remain in force. Public default still quarantined
pending the corrected live acceptance. Other service states/PIDs preserved
across the JM activation. Full block C acceptance is still in progress.

### Live corrected playback and remaining cold-cache waits

The authenticated public test of deb62bd, in normal foreground Brave, decoded
**1,229 frames across all 15 shots in the expected order**, with exactly 15 loads.
No same-shot backward jump above 100 ms was observed. Clock drift while playing
and not seeking: maximum **40.13 ms**, P95 **38.90 ms**. Player height remained
420 px across resources; all 16 recorded HTTP requests returned 200. The trace
contains 3,655 50-ms samples and frame callbacks; screenshots were also observed.
It uses the existing Google session, not synthetic credentials or a substitute
server. Anonymous clock/route traces are stored privately, not published media.

The cold run had transition waits up to **5.367 s**, so it is not declared a
seamless continuous playback PASS. Candidate **c6c5736** buffers a bounded lead
of three shots, evicts blobs outside one prior + three future shots, and marks
completion on either end path. A dedicated startup-buffer regression passes.
The immutable bundle and exact runtime preflight passed; activation is pending.

Real keyframe Save on wide shot 4 accepted the non-tenth **8.533333 s** endpoint
and yaw 166.2→170 at FOV 169. Backend comparisons show **only segment 3 changed**;
all 14 siblings and the sync-map are unchanged. Applying the saved POV visibly
cleared the old keyframes and restored its framing; Cancel retained the plan.

Native automated drag produced pointerdown(x=326.5,buttons=1), followed only by
pointermove(x=326.5,buttons=0), with no actual drag displacement or pointerup.
Do not report this as a successful drag or manufacture browser events. The
incomplete UI gesture was canceled without an edit, and one real manual drag
of cut 2 was requested. Do not deploy/close the workspace while that gesture is
pending. Afterward compare adjacent shots, then finish public buffering and R2
recovery acceptance. Default public playback remains OFF until those gates pass.

### Bounded buffering, human drag and R2 acceptance — 2026-12-02

The owner completed the real cut-2 drag in foreground Brave. The UI confirmed
“Cut saved”; the boundary is now 185.633333 s. Only adjacent segments 1 and 2
changed (duration / clip_start / master_start). All other segments, the wide
keyframes and the synchronization map stayed identical. There are still 15 shots.
This is a human gesture backed by before/after artifacts, not a simulated DOM drag.

Candidate **c6c5736** was activated only in JM after Owner-confirmed closure of
generation 25. Cold reopening in generation 26 restored all six primary metadata
files byte-identically; zero managed audiovisual files were present before reopen.
All 60 protected Push metadata hashes were unchanged. An idle VM shutdown during
the subsequent gap was retained; the same existing VM was started again without
changing resources or configuration, and generation 27 reopened the same project.

Authenticated public Brave buffering trace: **1,246 presented frames**, all 15
shots in order, all 16 HTTP requests successful, AV clock drift max **49.332 ms**,
P95 **44.065 ms**. Fourteen transition gaps range **23–155 ms**, total 1.326 s,
versus the earlier 5.367 s maximum. Initial preparation took **15.474 s** for three
private previews. Visible video height remained 420 px (0 only before first load).

The trace explicitly records a trusted Pause click and a later Play click,
36.265 s apart. Accordingly it has 16 loads, not 15, and wall duration 122.332 s;
this interval is not attributed to buffering. A 200 ms frame rewind on that resume
exposed the old timeupdate-derived seek position. **25a4726** records the actual
master position on Stop; targeted regression and all 18 JS/bridge/editor tests pass.
There were no other same-source backward frame jumps above 100 ms. Raw traces
remain private; no credentials, original paths or recordings are published.

The immutable **25a4726 / Engine API 83e7088 / renderer 5e8e4f3 / Mixer f15ff91**
bundle passed the exact runtime manifest/hash preflight. After generation 27 closed
through authenticated Owner, six metadata hashes remained identical and zero
audiovisual files remained locally. Consistent SQLite/configuration backups and
R2-compatible rollback to c6c5736 were preserved. Only JM portal/broker restarted;
protected other service states/PIDs were unchanged. Free disk at activation:
**33.65 GiB**. Default review is now opted in by the authenticated Owner bridge;
other deployed labs and entry points were not changed.

Final public reload/recovery and exact-position pause/resume are being verified;
do not infer those final PASS results from the fixture tests above. No imports,
synchronization or final concert render were repeated; block D is not started.

### Final deployed public acceptance — 25a4726, generation 28

Normal Brave reload recovered the existing Frames phase and all 15 shots through
the real Google session, gateway, broker and a new isolated worker. The review
button was visible **without setting an acceptance flag**. Instrumentation read
the bridge's existing default as true; it did not grant authentication or replace
the backend. The restored project retained all six metadata hashes exactly, and
all 60 protected Push metadata hashes remained identical.

The final live trace contains **3,235 clock samples / 1,262 presented frames**:
- shot order exactly **0…14**, 16 loads including one deliberate pause/resume;
- **zero same-source backward frame jumps above 100 ms**, including resume;
- 14 transitions **38–160 ms**; video/master clock difference max **49.474 ms**,
  P95 **45.744 ms** while settled and playing;
- all **16 requests HTTP 200**, 420 px video height throughout presented sources;
- normal **“Review finished.”** at the end, both media clocks stopped;
- pause at master **178.38618 s**, resume at **178.399999 s** (13.819 ms forward
  frame-step rounding), instead of the former 200 ms rewind.

After recovery the real shot-4 dialog showed yaw166.2/pitch−21.3/FOV169 and its
enabled keyframes at **0 / 8.533333 s**, ending yaw170. Cancel closed the read-only
check; the plan was not resaved. Cut 2 remained185.633333 s. Final backend check:
all six metadata hashes unchanged, 15 shots, **33.26 GiB free**. The editor was
left open in Frames, with its normal Play edit control, without DevTools.

Evidence files are private clock/path-only JSON traces, not media or credentials.
This is focused authenticated public Brave acceptance, not a rerun of the general
Linux journey or a certification of final original-quality export (block D).

#### Measurement scope and remaining performance work

| Operation | Actual measurement | Scope |
|---|---:|---|
| Edit read | 3.177 s | Authenticated public API; Engine46.9 ms / Owner3057 ms |
| Full preview read | 3.172 s | Authenticated public API; existing shot, no final render |
| Cut Save | 7.32 s | Real human drag, browser Network duration |
| Initial buffered Play | 15.474 s | Three private previews, earlier c6 live run |
| Final shot transitions | 38–160 ms | Presented-frame callbacks in deployed Brave |
| Save shot / Swap click latency | Not retained | Functionality previously passed; no invented timing |

The remaining C4 item is a complete comparable latency capture for Save shot and
Swap. Their existing functional acceptance is retained; no extra mutations were
made to the preserved user montage solely to manufacture benchmark numbers.
Playback, real drag, keyframe isolation and cold R2 recovery are now verified and
enabled in JM. Do not describe the outstanding timing capture as already passed.
