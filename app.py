"""Montara server.

Montara is a separate product built on top of the Zucker Editor engine.
The engine lives in ./engine as a git submodule pinned to an exact commit and
is NEVER modified from this repository. Montara only:
  * serves its own web interface (./web) instead of Zucker's,
  * keeps its own data folder (never ~/ZuckerVideos),
  * sets the engine's branding to Montara (no ZuckerZauber card or logo),
  * reuses the engine's HTTP API (/api/v1/...) unchanged.

Run:  python app.py [--host 127.0.0.1] [--port 8080]
"""
from __future__ import annotations

import argparse
import json
import re
import logging
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "engine"
WEB = ROOT / "web"
BRAND = WEB / "brand"
FIXTURES = ROOT / "tests" / "fixtures"
# Sample material preloaded per mode while Montara is in testing.
# Stage and Pulse: three cameras + the mixed master (no separate tracks; those are for the mixer).
SAMPLE_SETS = {
    # Stage: the song as separate instrument tracks (Montara mixes them); variant "master": the finished mix.
    "youtube_master": ["much-to-me/cam-sony.mp4", "much-to-me/cam-fixed.mp4", "much-to-me/cam-360.mp4", "much-to-me/master.mp3"],
    "reel": ["much-to-me/cam-sony.mp4", "much-to-me/cam-fixed.mp4", "much-to-me/cam-360.mp4", "much-to-me/master.mp3"],
    "show": ["real/talk.mp4"],
    "youtube": ["much-to-me/cam-sony.mp4", "much-to-me/cam-fixed.mp4", "much-to-me/cam-360.mp4"]
    + [f"much-to-me/stems/{name}.mp3" for name in (
        "Kick", "Snare", "HH", "OV", "Bass", "Guit", "KeysL", "Keys-R", "vox-1")],
}
DEFAULT_DATA = Path.home() / "MontaraData"
# Shown at the bottom of every page, so it is obvious which build is running.
MONTARA_VERSION = "0.71 · 2026-11-08 · Verified cameras and smooth views"


def _build_label() -> str:
    """Version plus the exact commit, so every update shows a different footer."""
    sha = os.environ.get("MONTARA_BUILD_SHA", "")[:7]
    if not sha:
        try:
            sha = subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "--short", "HEAD"],
                                 capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            sha = ""
    return f"{MONTARA_VERSION} · {sha}" if sha else MONTARA_VERSION


BUILD_LABEL = _build_label()
BRANDING_MODES = {"montara", "mine", "none"}


def _prepare_environment(data_root: Path) -> None:
    if not (ENGINE / "server" / "api.py").is_file():
        raise SystemExit("The engine is missing. Run: git submodule update --init")
    # Montara never shares data with a local Zucker Editor install.
    os.environ["ZUCKER_DATA_ROOT"] = str(data_root)
    os.environ["MONTARA_LOCAL_DIRECTOR"]="1"
    os.environ["ZUCKER_MIXER_STATE_ROOT"] = str(data_root / "Mixer" / "state")
    data_root.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ENGINE))
    # The engine resolves bundled assets relative to its own folder.
    os.chdir(ENGINE)


def _apply_branding(mode: str, data_root: Path) -> dict:
    """Write the engine's branding override. Montara assets replace Zucker's;
    'mine' uses the uploaded logo; 'none' removes watermark, intro and outro."""
    from server.inbox import load_global_config, save_global_config

    config = load_global_config()
    config["branding"] = {
        "mode": "none" if mode == "none" else ("custom" if mode == "mine" else "default"),
        "logo_path": str(BRAND / "montara-logo.png"),
        "watermark_path": str(BRAND / "montara-watermark.png"),
        "intro_card": False,
        "bookends": "within-content",
        "corner_only": mode == "montara",
    }
    mine = data_root / "Branding" / "my-logo.png"
    if mode == "mine" and mine.is_file():
        config["personal_logo_path"] = str(mine)
    else:
        config.pop("personal_logo_path", None)
    config["montara_branding_mode"] = mode
    save_global_config(config)
    return {"mode": mode, "has_logo": mine.is_file()}


def _initialize_branding(data_root):
    from server.inbox import load_global_config
    saved=load_global_config()
    # An absent cold logo is not a user request to remove it. Explicit branding
    # operations still use _apply_branding after the broker restores Branding.
    if os.environ.get('MONTARA_JM_DEFER_VIDEO_RECOVERY')=='1' and saved.get('branding'):
        return
    _apply_branding(str(saved.get('montara_branding_mode') or 'montara'),data_root)


def create_montara_app(data_root: Path = DEFAULT_DATA, samples: bool = True):
    data_root = Path(data_root).expanduser().resolve()
    desktop_data = (Path.home() / 'ZuckerVideos').resolve()
    if data_root == desktop_data or data_root.is_relative_to(desktop_data):
        raise ValueError('Choose a separate Montara data folder.')
    # The production JM launcher is independently pinned and can still set its
    # historical Engine SHA. The mounted app must verify the actual release
    # before the Engine creates a recipe; never weaken the Companion proof.
    if ROOT == Path('/opt/montara-jm') and os.environ.get('MONTARA_JM_DEFER_VIDEO_RECOVERY')=='1':
        bundle=Path('/opt/montara-engine')
        if (bundle/'native-renderer-compatibility.json').is_file():
            from renderer_compatibility import mounted_renderer_server_revision
            os.environ['MONTARA_ENGINE_SHA']=mounted_renderer_server_revision(ROOT,bundle)
    _prepare_environment(data_root)
    from flask import jsonify, request, send_from_directory
    from server.api import create_app
    from server.inbox import classify_paths, load_global_config

    # Re-open this preview's last project after a worker restart, without rerunning it.
    last_path=Path(str(load_global_config().get("last_project_path") or data_root/'__none__')).expanduser().resolve()
    saved_project=str(last_path) if last_path.is_relative_to(data_root.resolve()) and (last_path/'project.json').is_file() else None
    if os.environ.get('MONTARA_JM_DEFER_VIDEO_RECOVERY')=='1':
        # Only the JM broker sets this trusted worker environment. Do not open
        # a cold video (and migrate its metadata) before the operation's R2
        # recovery. Stage resumes through its existing authenticated open API.
        saved_project=None
    from show_editor_state import bind_editor_callbacks, register_editor_state
    bind_editor_callbacks()
    app = create_app(project_path=saved_project, dev=False)
    register_editor_state(app)
    from retention import start as start_retention
    start_retention(app, data_root)
    # Swap the interface: same engine API, Montara's own pages.
    from show_library import register_show_library
    register_show_library(app, data_root)
    from green_library import register_green_library
    register_green_library(app, FIXTURES)
    from source_cache import register_source_cache
    register_source_cache(app, data_root, FIXTURES)
    from media_access import register_media_access
    register_media_access(app, remote=bool(os.environ.get("MONTARA_SESSION_TOKEN")))
    from music_shelf import register_music_shelf
    register_music_shelf(app, data_root, FIXTURES / 'music')
    from show_cut_edit import register_show_cut_edit
    register_show_cut_edit(app, data_root)
    from show_direction import register_show_direction
    register_show_direction(app, data_root)
    from show_playback import register_show_playback
    register_show_playback(app, data_root)
    from show_samples import register_show_samples, show_examples, show_inputs
    register_show_samples(app, FIXTURES, samples, data_root)
    from push_pack import register_push_pack
    register_push_pack(app, data_root, FIXTURES)
    from recovery import register_recovery
    register_recovery(app, data_root)
    mix_jobs: dict[str, dict] = {}
    from full_session import register_full_session
    register_full_session(app, data_root, FIXTURES, mix_jobs=mix_jobs)
    from mastering import register_mastering
    register_mastering(app, data_root, FIXTURES)
    from resumable_upload import register_resumable_upload
    register_resumable_upload(app, data_root, lambda paths: classify_paths(paths, allow_still=True))
    from montara_ai import AIService
    app.extensions['montara_ai'] = AIService(data_root)
    app.static_folder = str(WEB)
    app.view_functions["index"] = lambda: send_from_directory(WEB, "index.html")
    app.config["MONTARA"] = True
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    # Someone is really using Montara: the VM idle watchdog (deploy/vm/idle_shutdown.sh)
    # powers the machine off when this file is old and no engine work is running.
    # Background polls of status do not count, so an open but unused page lets it sleep.
    activity_file = data_root / ".last-activity"
    polls = re.compile(r"^/(api/v1/wizard/(status|review)|montara/(mix|session)/[a-f0-9]+|montara/version|montara/uploads)$")
    last_touch = [0.0]

    @app.before_request
    def montara_mark_activity():
        now = time.time()
        if now - last_touch[0] < 30 or (request.method == "GET" and polls.match(request.path)):
            return None
        last_touch[0] = now
        try:
            activity_file.write_text(str(int(now)))
        except OSError:
            pass
        return None

    @app.post("/montara/activity")
    def montara_activity():
        return "", 204

    @app.before_request
    def montara_raw_camera_guard():
        if request.method != "POST" or request.path not in {"/api/v1/wizard/upload", "/api/v1/inputs/upload"}:
            return None
        from urllib.parse import unquote
        names = [unquote(request.headers.get("X-Zucker-Filename", ""))]
        if request.mimetype != "application/octet-stream":
            names += [storage.filename or "" for storage in request.files.values()]
        if any(Path(name).suffix.lower() in {".insv", ".msv", ".insp", ".lrv", ".360"} for name in names):
            return jsonify({"error": {"message": "Export a stitched 360 MP4 (equirectangular) from your camera app first. Camera-original INSV/MSV files cannot be edited here."}}), 415

    @app.after_request
    def montara_no_stale_interface(response):
        if request.path == '/api/v1/edit/native-recipe' and response.status_code == 200:
            from resumable_upload import reconnect_preview_original
            payload = response.get_json()
            from renderer_compatibility import native_renderer_revision
            server_engine=payload['engine']
            payload['engine']=native_renderer_revision(ENGINE,server_engine)
            payload['server_engine']=server_engine
            for source in payload.get('sources', []):
                path = Path(source['path']).resolve()
                if path.is_relative_to(data_root.resolve()):
                    original = reconnect_preview_original(path, data_root / 'Uploads')
                    if original:
                        source['original'] = original
                        source['preview'] = True
            response.set_data(app.json.dumps(payload))
        # Never let a browser keep an older interface after an update.
        if request.path in {"/", "/index.html"} or request.path.endswith((".js", ".css", ".html")):
            response.headers["Cache-Control"] = "no-store"
        if response.status_code in (200,206) and request.args.get('download_name') and (request.path == "/api/v1/wizard/result" or (request.path.startswith("/montara/mix/") and request.path.endswith("/result"))):
            from urllib.parse import quote
            import unicodedata
            name=re.sub(r'[/\\\x00-\x1f\x7f]','-',request.args['download_name']).strip() or 'Montara.mp4'
            # Keep the project spelling, spaces and internal dots. RFC 5987
            # supplies the exact Unicode filename; ASCII is for older clients.
            ascii_name=unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode() or 'Montara.mp4'
            response.headers.set('Content-Disposition','attachment',filename=ascii_name,**{'filename*':"UTF-8''"+quote(name,safe='')})
        return response

    @app.get("/montara/show-studio")
    def montara_show_studio():
        from flask import redirect
        return redirect("/?mode=show")

    @app.get("/montara/show/sample")
    def montara_show_sample():
        if not samples:return '',404
        example=show_examples(FIXTURES).get(request.args.get("variant","normal"))
        if example:
            return send_from_directory(FIXTURES / "show",example['video'])
        return send_from_directory(FIXTURES / "real", "talk.mp4")

    @app.get("/montara/version")
    def montara_version():
        return jsonify({"version": BUILD_LABEL})

    @app.get("/montara/audio")
    def montara_audio():
        """Stream an uploaded or bundled audio file so the page can choose the song range."""
        from flask import abort, send_file
        try:
            path = Path(request.args.get("path", "")).resolve()
        except (OSError, ValueError):
            abort(404)
        allowed = path.is_relative_to(data_root) or path.is_relative_to(FIXTURES.resolve())
        if not allowed or not path.is_file() or path.suffix.lower() not in {".wav", ".mp3", ".m4a", ".aif", ".aiff", ".flac", ".ogg", ".opus"}:
            abort(404)
        return send_file(path, conditional=True)

    @app.get("/montara/companion/version")
    def montara_companion_version():
        """Expected local video-engine commit; never report secrets or paths."""
        import re
        try:
            # The running checkout is authoritative when Git is available:
            # service environment variables can contain a pre-update SHA.
            try:
                sha = subprocess.check_output(
                    ["git", "-C", str(ENGINE), "rev-parse", "HEAD"],
                    text=True, stderr=subprocess.DEVNULL, timeout=5).strip()
            except (OSError, subprocess.SubprocessError):
                sha = os.environ.get("MONTARA_ENGINE_SHA", "")
            if not re.fullmatch(r"[a-f0-9]{40}", sha):
                raise ValueError("Unversioned engine")
        except (OSError, subprocess.SubprocessError, ValueError):
            return jsonify(error="Companion version unavailable"), 503
        from renderer_compatibility import native_renderer_revision
        try:
            renderer=native_renderer_revision(ENGINE,sha)
        except (ValueError,OSError,KeyError):
            return jsonify(error='Companion renderer compatibility could not be verified'),503
        return jsonify(engine=renderer,server_engine=sha,download='/montara/companion/download')

    @app.get("/montara/companion/download")
    def montara_companion_download():
        """Download a single native macOS .pkg, not a ZIP or shell script.

        Only serve a package pinned to the engine currently used by JM.
        A notarized package may replace the beta package at this path later;
        installation always requires the Mac owner's explicit OS consent.
        """
        import re
        from flask import send_file
        try:
            engine = subprocess.check_output(
                ["git", "-C", str(ENGINE), "rev-parse", "HEAD"],
                text=True, stderr=subprocess.DEVNULL, timeout=5,
            ).strip()
            if not re.fullmatch(r"[a-f0-9]{40}", engine):
                raise ValueError("No versioned video engine")
        except (OSError, subprocess.SubprocessError, ValueError):
            return jsonify(error="Companion engine version is unavailable."), 503
        package = data_root / "Installers" / f"Montara-Companion-{engine[:8]}.pkg"
        if not package.is_file() or package.stat().st_size < 1024:
            return jsonify(error="The matching Mac installer has not been published yet."), 503
        return send_file(package, mimetype="application/octet-stream", as_attachment=True,
                         download_name=f"Montara-Companion-{engine[:8]}.pkg", max_age=0)

    # I5: opt-in release selection. No unsigned QA installer is published here.
    # Keep the legacy Mac QA endpoint unchanged until Chema validates migration.
    # Legacy local-video tests load companion/companion.py as the top-level
    # module `companion`. That is deliberately a standalone process and is
    # not a Python package. Import the independent I5 release catalog by its
    # pinned source file instead of inheriting that unrelated sys.modules
    # entry (also makes the app factory deterministic across test order).
    import importlib.util
    catalog_file = ROOT / "companion" / "release_catalog.py"
    catalog_spec = importlib.util.spec_from_file_location(
        "montara_app_release_catalog", catalog_file)
    if catalog_spec is None or catalog_spec.loader is None:
        raise RuntimeError("Companion release catalog unavailable")
    catalog_module = importlib.util.module_from_spec(catalog_spec)
    catalog_spec.loader.exec_module(catalog_module)
    companion_releases_blueprint = catalog_module.companion_releases_blueprint

    def _current_companion_engine_sha():
        try:
            return subprocess.check_output(
                ["git", "-C", str(ENGINE), "rev-parse", "HEAD"],
                text=True, stderr=subprocess.DEVNULL, timeout=5,
            ).strip()
        except (OSError, subprocess.SubprocessError):
            return os.environ.get("MONTARA_ENGINE_SHA", "")

    app.register_blueprint(companion_releases_blueprint(
        data_root / "Installers", _current_companion_engine_sha,
    ))

    def _current_companion_renderer_sha():
        from renderer_compatibility import native_renderer_revision
        return native_renderer_revision(ENGINE,_current_companion_engine_sha())

    app.register_blueprint(companion_releases_blueprint(
        data_root / "Installers", _current_companion_renderer_sha, stable=True,
    ))

    _initialize_branding(data_root)

    @app.get("/montara/samples")
    def montara_samples():
        """Test footage that ships with the repo, preloaded while Montara is in testing."""
        platform = request.args.get("platform", "")
        variant = request.args.get("variant", "")
        names = SAMPLE_SETS.get(f"{platform}_{variant}" if variant else platform, [])
        example=show_examples(FIXTURES).get(variant or "normal") if platform=="show" else None
        if example:names=["show/"+example['video']]
        files = [FIXTURES / name for name in names if (FIXTURES / name).is_file()]
        if not samples or not files:
            return jsonify({"enabled": False})
        paths = [str(path) for path in files]
        by_path = {}
        for folder in {path.parent for path in files}:
            viewpoints_file = folder / "viewpoints.json"
            if viewpoints_file.is_file():
                for name, value in json.loads(viewpoints_file.read_text()).items():
                    by_path[str(folder / name)] = value
        classified = classify_paths(paths)
        if platform == 'reel' and not classified.get('master'):
            return jsonify(enabled=False, error={'message':'The Push example needs its song master. Please reopen the example after the update.'}), 503
        return jsonify({"enabled": True, "viewpoints": by_path, "example": example, "inputs": show_inputs(FIXTURES, variant) if example else {}, **classified})

    @app.get("/montara/branding")
    def montara_branding_get():
        mode = str(load_global_config().get("montara_branding_mode") or "montara")
        return jsonify({"mode": mode, "has_logo": (data_root / "Branding" / "my-logo.png").is_file()})

    @app.post("/montara/branding")
    def montara_branding_set():
        mode = str((request.get_json(silent=True) or {}).get("mode") or "montara")
        if mode not in BRANDING_MODES:
            return jsonify({"error": {"message": "mode must be montara, mine or none"}}), 400
        if mode == "mine" and not (data_root / "Branding" / "my-logo.png").is_file():
            return jsonify({"error": {"message": "Upload your logo first"}}), 400
        return jsonify(_apply_branding(mode, data_root))

    @app.post("/montara/logo")
    def montara_logo():
        """Store the person's logo as a PNG (transparent background recommended)."""
        storage = request.files.get("file")
        if not storage:
            return jsonify({"error": {"message": "file is required"}}), 400
        from PIL import Image

        target = data_root / "Branding" / "my-logo.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            image = Image.open(storage.stream).convert("RGBA")
        except Exception:
            return jsonify({"error": {"message": "That file is not an image"}}), 400
        image.thumbnail((1600, 1600))
        image.save(target)
        return jsonify({"has_logo": True, **_apply_branding("mine", data_root)})

    from audio_project_api import register_audio_project_api
    register_audio_project_api(app,data_root,FIXTURES,remote=bool(os.environ.get("MONTARA_SESSION_TOKEN")))

    # ---- mixer: one song, separate tracks -> auto-mix -> faders -> master MP3 ----
    mix_lock = threading.Lock()  # the mixer engine keeps module-level state: one job at a time

    def _mix_worker(job_id: str, action: str, payload: dict) -> None:
        job = mix_jobs[job_id]
        with mix_lock:
            try:
                sys.path.insert(0, str(ROOT))
                from mixer_adapter.single_song import SingleSongMix

                mixer = job.get("mixer") or SingleSongMix(job["tracks_dir"], job["work_dir"], track_types=job.get("track_types"))
                job["mixer"] = mixer
                if action == "analyze":
                    started=time.monotonic()
                    job["plan"] = mixer.analyze()
                    job["analysis_ms"]=round((time.monotonic()-started)*1000,1)
                    if job.get("analysis_key"):
                        from mixer_preview_cache import save_plan
                        save_plan(job["preview_cache"],job["analysis_key"],job["plan"])
                else:
                    reference = payload.get("reference")
                    mixer.reference = Path(reference) if reference else None
                    out = mixer.render(payload.get("faders") or {}, job["work_dir"] / "mix.wav", payload.get("mutes") or {}, payload.get("effects"), eq=payload.get("eq"), pans=payload.get("pans"))
                    job["master"] = classify_paths([str(out)])
                    job["master_path"] = str(out)
                job["status"] = "ready" if action == "analyze" else "done"
            except Exception as exc:  # report, never crash the server
                logging.getLogger("montara.mixer").exception("Mix %s failed", action)
                job["status"] = "failed"
                job["error"] = str(exc) or exc.__class__.__name__

    def _mix_public(job: dict) -> dict:
        return {key: job.get(key) for key in ("id", "status", "error", "plan", "master_path", "reference", "analysis_cache_hit", "source_hash_ms", "analysis_ms")}


    @app.get("/internal/worker/restored-native")
    def internal_worker_restored_native():
        if os.environ.get("MONTARA_WORKER_NATIVE_EDITOR") != "1":
            return jsonify(error="Unavailable"), 404

        try:
            import json
            from pathlib import Path

            receipt = data_root.parent / "restored-native.json"

            if receipt.is_symlink() or not receipt.is_file():
                return jsonify(error="Missing project"), 404

            if receipt.stat().st_size > 262144:
                raise ValueError("Invalid receipt")

            document = json.loads(receipt.read_text())

            if type(document) is not dict:
                raise ValueError("Invalid document")

            if set(document) != {"project", "paths"}:
                raise ValueError("Invalid fields")

            if type(document["paths"]) is not list:
                raise ValueError("Invalid paths")

            root = data_root.resolve(strict=True)
            project = Path(document["project"])

            if not project.resolve(strict=True).is_relative_to(root):
                raise ValueError("Invalid project")

            if not project.is_dir():
                raise ValueError("Missing project")

            for value in document["paths"]:
                path = Path(value)
                if not path.resolve(strict=True).is_relative_to(root):
                    raise ValueError("Invalid media")
                if not path.is_file():
                    raise ValueError("Missing media")

            import hashlib

            hashes = []

            for value in document["paths"]:
                with Path(value).open("rb") as source:
                    hashes.append(
                        hashlib.file_digest(
                            source, "sha256"
                        ).hexdigest()
                    )

            document["hashes"] = hashes

            return jsonify(document)

        except (OSError, ValueError, RuntimeError, TypeError):
            return jsonify(error="Invalid restored project"), 409

    @app.post("/internal/worker/editor-plan")
    def internal_worker_editor_plan():
        if os.environ.get("MONTARA_WORKER_NATIVE_EDITOR") != "1":
            return jsonify(error="Unavailable"), 404
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or set(payload) != {"project"}:
            return jsonify(error="Invalid request"), 400
        project = payload["project"]
        if not isinstance(project, str) or len(project) > 4096:
            return jsonify(error="Invalid project"), 400
        try:
            from urano.native_editor_plan import read_editor_plan
            return jsonify(read_editor_plan(data_root.parent, project))
        except (OSError, ValueError, RuntimeError, TypeError):
            return jsonify(error="Invalid editor plan"), 409

    @app.get("/internal/worker/mixer-tracks")
    def internal_worker_mixer_tracks():
        if os.environ.get("MONTARA_WORKER_PREPARED_MIXER")!="1":
            return jsonify(error="Unavailable"),404
        receipt=data_root.parent/"prepared-tracks.json"
        if receipt.is_symlink() or not receipt.is_file() or receipt.stat().st_size>32768:
            return jsonify(error="Invalid worker receipt"),409
        try:
            import json
            from mixer_adapter.source_access import resolve_mix_sources
            tracks=json.loads(receipt.read_text())
            paths=resolve_mix_sources(tracks,data_root,FIXTURES,remote=True)
            return jsonify(tracks=[str(p) for p in paths])
        except (ValueError,OSError,TypeError):
            return jsonify(error="Invalid prepared tracks"),409

    @app.post("/montara/mix")
    def montara_mix_start():
        """Start the auto-mix for a list of registered audio tracks (paths)."""
        from mixer_adapter.source_access import resolve_mix_sources
        try:
            requested = (request.get_json(silent=True) or {}).get("tracks")
            prepared = os.environ.get("MONTARA_WORKER_PREPARED_MIXER") == "1"
            if prepared:
                import json as worker_json
                receipt = data_root.parent / "prepared-tracks.json"
                if receipt.is_symlink() or not receipt.is_file() or receipt.stat().st_size > 32768:
                    raise ValueError("Invalid worker receipt")
                if requested != worker_json.loads(receipt.read_text()):
                    raise ValueError("Unauthorized Mixer tracks")
            files = resolve_mix_sources(
                requested, data_root, FIXTURES,
                remote=prepared or bool(os.environ.get("MONTARA_SESSION_TOKEN")),
            )
        except ValueError as exc:
            return jsonify({"error": {"message": str(exc)}}), 400
        from resumable_upload import preview_original
        if any(preview_original(path) for path in files):
            return jsonify({"error": {"message": "These tracks were sent as light previews for Full session. "
                                                 "Tick Full session, or remove them and add them again."}}), 400
        import track_types
        body=request.get_json(silent=True) or {}
        types=track_types.validate(body.get("track_types"))
        key=None;hash_ms=0
        if body.get("session_preview_key"):
            try:
                from full_session import prepared_preview
                session=files[0].parents[3]
                if session.parent!=data_root/'Sessions':
                    raise ValueError('Not a prepared Session preview.')
                data=json.loads((session/'session.json').read_text())
                prepared=prepared_preview(data)
                if (not prepared or prepared['key']!=body['session_preview_key']
                        or sorted(map(str,files))!=sorted(data['preview_tracks'])):
                    raise ValueError('The prepared song changed. Reopen its Mixer.')
                from mixer_preview_cache import source_key
                started=time.monotonic();key=source_key(files,types,ROOT)
                hash_ms=round((time.monotonic()-started)*1000,1)
            except (ValueError,OSError,KeyError) as exc:
                return jsonify(error={'message':str(exc)}),409
        job_id = uuid.uuid4().hex[:12]
        work = data_root / "Mixer" / job_id
        tracks_dir = work / "tracks"
        tracks_dir.mkdir(parents=True, exist_ok=True)
        for path in files:  # the mixer reads a folder; link, never copy big files
            target = tracks_dir / path.name
            if target.is_symlink() and target.resolve()!=path:
                return jsonify(error={'message':'Mixer cache source differs.'}),409
            if not target.exists() and not target.is_symlink():
                try:
                    target.symlink_to(path)
                except OSError:
                    import shutil
                    shutil.copy2(path, target)
        import track_types
        mix_jobs[job_id] = {"id": job_id, "status": "analyzing", "tracks_dir": tracks_dir, "work_dir": work,
                            "track_types": types,"analysis_key":key,"source_hash_ms":hash_ms,"analysis_cache_hit":False}
        if key:
            from mixer_preview_cache import load_plan
            cache=data_root/'Mixer'/'preview-cache'/key
            cache.mkdir(parents=True,exist_ok=True)
            mix_jobs[job_id]['preview_cache']=cache
            (work/'preview-cache.json').write_text(json.dumps({'key':key}))
            try:plan=load_plan(cache,key,tracks_dir,[p.name for p in files])
            except (ValueError,OSError,KeyError,TypeError) as exc:
                mix_jobs.pop(job_id,None)
                return jsonify(error={'message':'Automatic Mixer cache could not be verified. '+str(exc)}),409
            if plan is not None:
                mix_jobs[job_id].update(status='ready',plan=plan,analysis_cache_hit=True,analysis_ms=0)
                return jsonify(_mix_public(mix_jobs[job_id])),200
        threading.Thread(target=_mix_worker, args=(job_id, "analyze", {}), daemon=True).start()
        return jsonify(_mix_public(mix_jobs[job_id])), 202

    @app.get("/montara/mix/<job_id>")
    def montara_mix_status(job_id: str):
        job = mix_jobs.get(job_id)
        return (jsonify(_mix_public(job)), 200) if job else (jsonify({"error": {"message": "unknown mix"}}), 404)

    @app.get("/montara/mix/<job_id>/track/<path:name>")
    def montara_mix_track(job_id: str, name: str):
        """Serve one track to the browser for the live fader preview."""
        job = mix_jobs.get(job_id)
        if not job:
            return jsonify({"error": {"message": "unknown mix"}}), 404
        source = job["tracks_dir"] / Path(name).name
        if request.args.get("format") == "wav" or not source.is_file():
            return send_from_directory(job["tracks_dir"], Path(name).name)
        from flask import send_file
        # A compressed copy for the browser preview: a 60 s float WAV is ~10 MB, this ~1 MB.
        light = job.get("preview_cache",job["work_dir"]) / "preview-light" / (Path(name).stem + ".webm")
        if not light.is_file():
            light.parent.mkdir(parents=True, exist_ok=True)
            pending = light.with_suffix(".part.webm")
            done = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(source), "-vn", "-c:a", "libopus", "-b:a", "160k",
                                   "-f", "webm", str(pending)], capture_output=True, timeout=300)
            if done.returncode != 0:
                return send_from_directory(job["tracks_dir"], Path(name).name)
            pending.replace(light)
        return send_file(light, mimetype="audio/webm", conditional=True)

    @app.get("/montara/mix/<job_id>/result")
    def montara_mix_result(job_id: str):
        job = mix_jobs.get(job_id)
        if not job or job.get("status") != "done":
            return jsonify({"error": {"message": "The master is not ready"}}), 404
        master = Path(job["master_path"])
        from mixer_adapter.single_song import clean_song_export
        clean_song_export(master)
        return send_from_directory(master.parent, master.name, mimetype="audio/mpeg")

    @app.get("/montara/mix/<job_id>/fx/<effect>/<path:name>")
    def montara_mix_fx(job_id: str, effect: str, name: str):
        job = mix_jobs.get(job_id)
        if not job or job.get("status") not in {"ready", "done", "failed"} :
            return jsonify({"error": {"message": "The mix is not ready"}}), 409
        try:
            with mix_lock:
                if not job.get("mixer"):
                    from mixer_adapter.single_song import SingleSongMix
                    job["mixer"]=SingleSongMix(job["tracks_dir"],job["work_dir"],track_types=job.get("track_types"))
                path = job["mixer"].effect_track(name, effect)
            return send_from_directory(path.parent, path.name, mimetype="audio/wav")
        except ValueError as exc:
            return jsonify({"error": {"message": str(exc)}}), 400

    @app.post("/montara/mix/<job_id>/reference")
    def montara_mix_reference(job_id: str):
        """Optional reference song for Matchering mastering."""
        job = mix_jobs.get(job_id)
        storage = request.files.get("file")
        if not job or not storage:
            return jsonify({"error": {"message": "file is required"}}), 400
        if job.get("status") not in {"ready", "done", "failed"} or job.get("reference_import", {}).get("status") == "importing":
            return jsonify({"error": {"message": "Wait for the current mix or reference to finish."}}), 409
        target = job["work_dir"] / ("reference" + (Path(storage.filename or "").suffix or ".wav"))
        storage.save(target)
        job["reference"] = str(target)
        job["reference_import"] = {"status": "ready", "title": storage.filename}
        return jsonify(_mix_public(job))

    @app.post("/montara/mix/<job_id>/reference/link")
    def montara_mix_reference_link(job_id: str):
        job = mix_jobs.get(job_id)
        if not job:
            return jsonify({"error": {"message": "Reopen the mixer before adding a reference."}}), 404
        if job.get("status") not in {"ready", "done", "failed"} or job.get("reference_import", {}).get("status") == "importing":
            return jsonify({"error": {"message": "Wait for the current mix or reference to finish."}}), 409
        from reference_import import reference_url, import_reference
        try:
            url = reference_url((request.get_json(silent=True) or {}).get("url", ""))
        except ValueError as exc:
            return jsonify({"error": {"message": str(exc)}}), 400
        job["reference_import"] = {"status": "importing"}
        def worker():
            try:
                target, title = import_reference(url, job["work_dir"])
                job["reference"] = str(target)
                job["reference_import"] = {"status": "ready", "title": title}
            except Exception as exc:
                logging.getLogger("montara.mixer").exception("Reference import failed")
                job["reference_import"] = {"status": "failed", "message": str(exc) if isinstance(exc, ValueError) else "Could not prepare this reference. Try another link or an audio file."}
        threading.Thread(target=worker, daemon=True).start()
        return jsonify(job["reference_import"]), 202

    @app.get("/montara/mix/<job_id>/reference/link")
    def montara_mix_reference_link_status(job_id: str):
        job = mix_jobs.get(job_id)
        if not job:
            return jsonify({"error": {"message": "Reopen the mixer before adding a reference."}}), 404
        return jsonify(job.get("reference_import") or {"status": "empty"})

    @app.post("/montara/mix/<job_id>/render")
    def montara_mix_render(job_id: str):
        job = mix_jobs.get(job_id)
        if not job or job.get("status") not in {"ready", "done", "failed"}:
            return jsonify({"error": {"message": "The mix is not ready"}}), 409
        if job.get("reference_import", {}).get("status") == "importing":
            return jsonify({"error": {"message": "The reference audio is still being prepared."}}), 409
        body = request.get_json(silent=True) or {}
        payload = {"faders": body.get("faders") or {}, "mutes": body.get("mutes") or {}, "reference": job.get("reference")}
        from mixer_adapter.single_song import validate_effects, validate_eq
        try:
            if "effects" in body:
                payload["effects"] = validate_effects(body["effects"], [t["file"] for t in job["plan"]["tracks"]])
            if body.get("eq"):
                payload["eq"] = validate_eq(body["eq"], [t["file"] for t in job["plan"]["tracks"]])
            if "pans" in body:
                from mixer_adapter.single_song import validate_pans
                payload["pans"] = validate_pans(body["pans"], [t["file"] for t in job["plan"]["tracks"]])
        except ValueError as exc:
            return jsonify({"error": {"message": str(exc)}}), 400
        job["status"] = "rendering"
        job.pop("error", None)
        threading.Thread(target=_mix_worker, args=(job_id, "render", payload), daemon=True).start()
        return jsonify(_mix_public(job)), 202

    @app.get("/montara/plans")
    def montara_plan_preview():
        return send_from_directory(WEB, "plans.html")

    @app.get("/montara/logo")
    def montara_logo_get():
        return send_from_directory(data_root / "Branding", "my-logo.png")

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Montara server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--data", type=Path, default=Path(os.environ.get("MONTARA_DATA", DEFAULT_DATA)))
    parser.add_argument("--no-samples", action="store_true", help="do not preload the test footage")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    data_root = args.data.expanduser().resolve()
    app = create_montara_app(data_root, samples=not args.no_samples)
    logging.getLogger("montara").info("Montara on http://%s:%s (data: %s)", args.host, args.port, data_root)
    app.run(host=args.host, port=args.port, threaded=True, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
