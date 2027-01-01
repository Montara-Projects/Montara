"""Isolated integration seam: existing JM guest/commercial UI + Core authority.

Local acceptance only. No legacy owner gateway, no second session store,
no product renders, no billing writes, no public deployment.
"""
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from urllib.parse import urlsplit
import re

from flask import Flask, Response, abort, jsonify, redirect, request
from montara_core.api.authenticated import SESSION
from montara_core.application.identity import AuthError
from urano.commercial_portal import commercial_portal_blueprint
from urano.commercial_catalog import PLANS
from urano.public_entry import public_entry_blueprint


@dataclass(frozen=True)
class OwnerView:
    owner_id: str


class CoreSessionView:
    """Adapt an already verified Core session to JM's read-only UI contract."""
    def __init__(self, auth):
        self._auth = auth

    def verify(self, token):
        try:
            return OwnerView(self._auth.session(token).account)
        except AuthError:
            return None


def build_local_preview(web_root, origin, *, auth, core_server, plan_resolver, product_store=None,product_billing=None,email_auth=False):
    return _build_web(
        web_root, origin,
        auth=auth,
        core_server=core_server,
        plan_resolver=plan_resolver,
        product_store=product_store,
        product_billing=product_billing,
        email_auth=email_auth,
        production=False,
    )


def _build_web(web_root, origin, *, auth, core_server, plan_resolver, product_store=None,product_billing=None,email_auth=False,production=False):
    """Compose the source-pinned Core HTTP boundary and real JM guest UI.

    The Core server must have been created with the same auth and origin.
    This is a deliberately limited acceptance adapter, not an Internet proxy.
    Only the existing Core login/me/project routes are forwarded.
    """
    parsed = urlsplit(origin)
    allowed_hosts = (
        {"montara.media"} if production
        else {"montara.test", "localhost", "127.0.0.1"}
    )

    if production and origin != "https://montara.media":
        raise ValueError("dedicated MAIN origin required")

    if (parsed.scheme != "https" or parsed.hostname not in
            allowed_hosts or parsed.path
            or parsed.query or parsed.fragment or parsed.username or parsed.password):
        raise ValueError("isolated HTTPS test origin required")
    if core_server.server_address[0] != "127.0.0.1":
        raise ValueError("Core must be loopback")
    if not callable(plan_resolver):
        raise ValueError("server-side plan lookup required")
    if product_billing is not None and product_store is None:raise ValueError('Core product required for billing')
    def verified_plan(actor):
        if product_billing is not None:return product_billing.reconcile_core(actor,product_store)
        plan = product_store.product_plan(actor) if product_store is not None else plan_resolver(actor)
        if plan is not None and plan not in PLANS:
            raise RuntimeError('invalid plan')
        return plan
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 131072
    app.register_blueprint(public_entry_blueprint(Path(web_root), origin,
                                                  core_login=True,product_enabled=product_store is not None, email_auth=email_auth))
    app.register_blueprint(commercial_portal_blueprint(
        CoreSessionView(auth), origin, ledger=None, billing=product_billing, plan_resolver=verified_plan,
        enforcement=product_store is not None, session_cookie=SESSION))

    if product_store is not None:
        from urano.modular_product_api import product_blueprint
        app.register_blueprint(product_blueprint(auth,product_store,billing=product_billing,origin=origin))

    @app.before_request
    def check_origin():
        if request.host_url.rstrip("/") != origin:
            abort(403)
        if len(request.cookies.getlist(SESSION)) > 1:
            abort(400)
        if request.method == "POST" and request.headers.get("Origin") != origin and not (product_billing is not None and request.path=="/api/product/billing/webhook"):
            abort(403)

    @app.after_request
    def no_cache(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @app.get("/")
    def home():
        return redirect("/urano/v1/public/")

    if email_auth:
        @app.get("/verify-email")
        @app.get("/reset-password")
        def public_auth_link():
            if request.query_string:
                abort(400)

            return app.view_functions["jm_public_entry.entry"]()

    @app.route("/auth/<operation>", methods=["GET", "POST"])
    @app.route("/api/<operation>", methods=["GET", "POST"])
    @app.route("/api/projects/<project_id>", methods=["GET"])
    def core_boundary(operation=None, project_id=None):
        path = request.path
        allowed = {
            ("/auth/login", "GET"), ("/auth/callback", "GET"),
            ("/auth/logout", "POST"), ("/api/me", "GET"),
            ("/auth/register", "POST"),
            ("/auth/email-login", "POST"),
            ("/auth/verify-email", "POST"),
            ("/auth/request-reset", "POST"),
            ("/auth/reset-password", "POST"),

            ("/api/projects", "GET"), ("/api/projects", "POST"),
        }
        if ((path, request.method) not in allowed and
                not (request.method == "GET" and project_id and
                     re.fullmatch(r"[0-9a-f-]{36}", project_id))):
            abort(404)
        if request.query_string and path != "/auth/callback":
            abort(400)
        try:
            query = request.query_string.decode("ascii")
        except UnicodeDecodeError:
            abort(400)
        if len(query) > 8192 or any(ord(c) < 33 for c in query):
            abort(400)
        target = path + ("?" + query if query else "")
        headers = {"Host": parsed.netloc}
        for name in ("Cookie", "Origin", "Content-Type"):
            value = request.headers.get(name)
            if value is not None:
                headers[name] = value
        # Never forward arbitrary identity, forwarding, or provider headers.
        body = request.get_data() if request.method == "POST" else None
        conn = HTTPConnection("127.0.0.1", core_server.server_port, timeout=10)
        try:
            conn.request(request.method, target, body=body, headers=headers)
            upstream = conn.getresponse()
            payload = upstream.read(2 * 1024 * 1024 + 1)
            if len(payload) > 2 * 1024 * 1024:
                return jsonify(error="response_too_large"), 502
            result = Response(payload, status=upstream.status)
            for name, value in upstream.getheaders():
                if name.lower() == "location" and path == "/auth/callback" and value == "/api/me":
                    value = "/urano/v1/public/"
                elif name.lower() == "location" and path == "/auth/logout" and value == "/auth/login":
                    value = "/urano/v1/public/"
                if name.lower() in {"set-cookie", "location"}:
                    result.headers.add(name, value)
                elif name.lower() in {"content-type", "cache-control", "x-content-type-options",
                    "referrer-policy", "x-frame-options", "content-security-policy",
                    "x-montara-session-context"}:
                    result.headers[name] = value
            return result
        except (OSError, ValueError, HTTPException):
            return jsonify(error="core_unavailable"), 503
        finally:
            conn.close()

    return app
