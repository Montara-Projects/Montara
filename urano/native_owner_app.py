"""Opt-in Owner API that displays ONLY Chema's original complete page.

This is a SMALL composition of existing Google PKCE/OIDC, Owner sessions,
catalog, root-broker gateway and pinned Chema web bundle. No dashboard,
project-picker, synthetic editor or new OAuth mechanism.

Operator must separately pin the worker launcher, source/secret storage,
Cloudflare origin and the exact JM/Engine bundles. Merely importing this
factory never changes the installed beta or starts any Engine process.
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, jsonify, redirect, request

from urano.google_flow import (
    OIDCSettings, GoogleProvider, PendingLogins, google_login_blueprint,
)
from urano.google_owner import GoogleOwnerStore
from urano.native_owner_browser_surface import native_owner_browser_blueprint
from urano.native_owner_web_gateway import native_owner_gateway_blueprint
from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
from urano.project_catalog import ProjectCatalog
from urano.session_auth import SESSION_COOKIE, SessionStore


def create_native_owner_api(private_dir: Path, *, settings: OIDCSettings,
                            chema_web_root: Path,
                            provider: GoogleProvider | None = None,
                            ensure_worker=None,
                            connect_worker=None,
                            media_worker=None,
                            private_media_root=None,
                            private_preview_limit_mib: int = 256,
                            commercial_billing=None, commercial_ledger=None, commercial_limits=False, public_entry=False) -> Flask:
    root=Path(private_dir)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Existing private Owner SQLite directory required")
    root=root.resolve(strict=True)
    web=Path(chema_web_root)
    if web.is_symlink() or not web.is_dir():
        raise ValueError("Exact original Chema web directory required")
    web=web.resolve(strict=True)
    origin_uri=urlsplit(settings.redirect_uri)
    origin=f"{origin_uri.scheme}://{origin_uri.netloc}"
    app=Flask("montara-native-chema-owner",static_folder=None)
    app.config["MAX_CONTENT_LENGTH"]=300_000
    sessions=SessionStore(root/"sessions.sqlite3")
    catalog=ProjectCatalog(root/"projects.sqlite3")
    registry=NativeOwnerWorkspaceRegistry(catalog)
    app.register_blueprint(google_login_blueprint(
        settings=settings,
        pending=PendingLogins(root/"pending.sqlite3"),
        owners=GoogleOwnerStore(root/"owners.sqlite3"),
        sessions=sessions,provider=provider,
        success_path="/urano/v1/native/", account_profile=True))
    app.register_blueprint(native_owner_browser_blueprint(
        sessions,https_origin=origin,web_root=web,commercial_ui=commercial_ledger is not None,public_entry=public_entry))
    if public_entry:
        from urano.public_entry import public_entry_blueprint
        app.register_blueprint(public_entry_blueprint(web,origin))
    bridge={}
    if ensure_worker is not None:
        bridge["ensure_worker"]=ensure_worker
    if media_worker is not None:
        bridge["media_worker"]=media_worker
        bridge["private_media_root"]=private_media_root
    if connect_worker is not None:
        bridge["connect_worker"]=connect_worker
    def resolved_commercial_plan(owner):
        # Explicit operator grants (including private Developer/testers) remain
        # authoritative; linked Stripe customers use verified sandbox status.
        manual=commercial_ledger.optional_plan(owner)
        if manual is not None:return manual
        try:
            return commercial_billing.managed_plan(owner) if commercial_billing is not None else None
        except Exception as exc:
            raise RuntimeError("Verified billing state unavailable") from exc
    if commercial_limits:
        if commercial_ledger is None or media_worker is None:raise ValueError("Commercial limits require Owner ledger and private media broker")
        lock_root=root/"commercial-locks"
        lock_root.mkdir(mode=0o700,exist_ok=True)
        if lock_root.is_symlink():raise ValueError("Invalid quota lock root")
        bridge.update(commercial_plan_resolver=resolved_commercial_plan,commercial_lock_root=lock_root)
    app.register_blueprint(native_owner_gateway_blueprint(
        sessions,registry,https_origin=origin,
        private_preview_limit_mib=private_preview_limit_mib,**bridge))

    # Module is independent of Owner, Worker and session storage. Only a
    # deployment-controlled release directory and renderer pin are consulted.
    from urano.companion_distribution import install_companion_distribution
    install_companion_distribution(app)

    if commercial_billing is not None:
        from urano.commercial import commercial_blueprint
        app.register_blueprint(commercial_blueprint(sessions, origin, commercial_billing))

    if commercial_ledger is not None:
        from urano.commercial_portal import commercial_portal_blueprint
        app.register_blueprint(commercial_portal_blueprint(sessions,origin,ledger=commercial_ledger,billing=commercial_billing,plan_resolver=resolved_commercial_plan,enforcement=commercial_limits))

    @app.post("/urano/v1/session/refresh")
    def refresh_csrf():
        if (request.host_url.rstrip("/")!=origin
                or request.headers.get("Origin")!=origin):
            return jsonify(error="Trusted HTTPS origin required"),403
        token=request.cookies.get(SESSION_COOKIE)
        if sessions.verify(token) is None:
            return jsonify(error="Authentication required"),401
        csrf=sessions.refresh_native_csrf(token)
        if csrf is None:
            return jsonify(error="Authentication required"),401
        response=jsonify(csrf=csrf)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        return response

    @app.get("/urano/v1/session/signed-out")
    def signed_out():
        if public_entry:return redirect("/",code=302)
        return '<meta charset="utf-8"><title>Montara Work</title><p>Sesión cerrada.</p><a href="/urano/v1/google/start">Iniciar sesión con Google</a>'

    @app.get("/urano/v1/session/account")
    def account():
        verified = sessions.verify(request.cookies.get(SESSION_COOKIE))
        if verified is None:
            return jsonify(error="Authentication required"), 401
        name, email, picture = verified.profile or ("", "", "")
        return jsonify(name=name, email=email, picture=picture,
                       language=sessions.language(verified.owner_id))

    @app.post("/urano/v1/session/language")
    def language():
        if request.host_url.rstrip("/") != origin or request.headers.get("Origin") != origin:
            return jsonify(error="Trusted HTTPS origin required"), 403
        verified = sessions.verify(request.cookies.get(SESSION_COOKIE))
        if verified is None:
            return jsonify(error="Authentication required"), 401
        if not verified.matches_csrf(request.headers.get("X-Urano-CSRF")):
            return jsonify(error="Invalid CSRF"), 403
        data = request.get_json(silent=True)
        value = data.get("language") if isinstance(data, dict) else None
        if value not in ("en", "es", "de", "fr"):
            return jsonify(error="Unsupported language"), 400
        return jsonify(language=sessions.language(verified.owner_id, value))

    @app.post("/urano/v1/session/logout")
    def logout():
        if request.host_url.rstrip("/") != origin or request.headers.get("Origin") != origin:
            return jsonify(error="Trusted HTTPS origin required"), 403
        token = request.cookies.get(SESSION_COOKIE)
        verified = sessions.verify(token)
        if verified is None:
            return jsonify(error="Authentication required"), 401
        if not verified.matches_csrf(request.headers.get("X-Urano-CSRF")):
            return jsonify(error="Invalid CSRF"), 403
        sessions.revoke(token)
        response = app.response_class(status=204)
        response.delete_cookie(SESSION_COOKIE, secure=True, httponly=True, samesite="Lax", path="/")
        return response

    @app.get("/")
    def front():
        if request.host_url.rstrip("/")!=origin:
            return jsonify(error="Trusted HTTPS origin required"),403
        if sessions.verify(request.cookies.get(SESSION_COOKIE)):
            return redirect("/urano/v1/native/",code=302)
        if public_entry:return redirect("/urano/v1/public/",code=302)
        return redirect("/urano/v1/google/start",code=302)

    @app.get("/healthz")
    def health():
        # Liveness, not a claim that the private broker is healthy or that
        # Stage/Mixer/Companion E2E is certified.
        return jsonify(ok=True,component="native-owner-portal")

    @app.after_request
    def no_private_cache(response):
        if request.path.startswith("/urano/v1/"):
            response.headers["Cache-Control"]="private, no-store"
            response.headers["X-Content-Type-Options"]="nosniff"
        return response

    return app
