"""Owner-authenticated commercial beta UI with optional verified entitlements.

Unassigned accounts remain on their existing beta access. Sandbox payments
never grant production entitlements. Only the operator can enable this surface.
"""
from pathlib import Path
from flask import Blueprint, jsonify, request, send_from_directory
from urano.session_auth import SESSION_COOKIE
from urano.commercial_catalog import PLANS,PAID,VERSION
from urano.commercial_owner_ledger import QuotaError

PREFIX='/urano/v1/native/commercial-ui'
ASSETS={'plan-cards.js','pilot.css','owner-commercial.js'}

def commercial_portal_blueprint(sessions,origin,*,ledger,billing=None,plan_resolver=None,enforcement=False,session_cookie=SESSION_COOKIE):
    bp=Blueprint('commercial_owner_ui',__name__,url_prefix=PREFIX)
    root=Path(__file__).resolve().parents[1]/'tools'/'commercial-pilot'
    @bp.before_request
    def verified():
        if request.host_url.rstrip('/')!=origin or request.headers.get('Origin') not in (None,origin):
            return jsonify(error='Trusted HTTPS origin required'),403
        if sessions.verify(request.cookies.get(session_cookie)) is None:
            return jsonify(error='Authentication required'),401
    @bp.get('/account')
    def account():
        session=sessions.verify(request.cookies.get(session_cookie))
        if session is None:return jsonify(error='Authentication required'),401
        try:plan=plan_resolver(session.owner_id) if plan_resolver else ledger.optional_plan(session.owner_id)
        except (QuotaError,ValueError):plan=None
        except RuntimeError:return jsonify(error="Billing temporarily unavailable"),503
        current=PLANS[plan].public() if plan and not PLANS[plan].invite_only else None
        state=None
        if billing is not None:
            try:state=billing.status(session.owner_id)
            except Exception:return jsonify(error='Billing temporarily unavailable'),503
        return jsonify(catalogue_version=VERSION,mode='beta-preview',enforcement=bool(enforcement and plan),
            checkout_enabled=billing is not None,checkout_mode='sandbox' if billing else None,
            prices_exclude_tax=bool(billing and getattr(billing.provider,'automatic_tax',False)),
            plan=current,private_plan=bool(plan and PLANS[plan].invite_only),
            plans=[PLANS[p].public() for p in PAID],trial=PLANS['free'].public(),subscription=state)
    @bp.get('/assets/<name>')
    def asset(name):
        if name not in ASSETS:return '',404
        return send_from_directory(root,name)
    return bp
