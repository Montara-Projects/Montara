"""Isolated Stripe sandbox integration and verified billing entitlement adapter."""
from __future__ import annotations

import sqlite3
import json
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from flask import Blueprint, jsonify, request
from urano.session_auth import SESSION_COOKIE

from urano.commercial_catalog import PAID as PUBLIC, PLANS, VERSION
PREFIX = "/urano/v1/commercial"
EVENTS = {"checkout.session.completed", "checkout.session.expired",
          "checkout.session.async_payment_succeeded", "checkout.session.async_payment_failed",
          "customer.subscription.created", "customer.subscription.updated",
          "customer.subscription.deleted", "invoice.paid", "invoice.payment_failed",
          "charge.dispute.created", "charge.refunded", "radar.early_fraud_warning.created"}
RISK_EVENTS = {"charge.dispute.created", "charge.refunded", "radar.early_fraud_warning.created"}


class Conflict(ValueError):
    pass


def secure_url(value, host):
    parsed = urlsplit(value or "")
    if parsed.scheme != "https" or parsed.netloc != host:
        raise ValueError("Unexpected payment destination")
    return value


class StripeSandbox:
    """Official SDK; isolated test credentials only. No card data handled here."""
    def __init__(self, key, webhook_secret, *, automatic_tax=False, return_path='/urano/v1/native/', integration_identifier="montara-jm-fkqzrcvt", portal_configuration=None):
        if not key.startswith(("sk_test_", "rk_test_")) or not webhook_secret.startswith("whsec_"):
            raise ValueError("Stripe sandbox credentials required")
        import stripe
        self.sdk = stripe
        self.client = stripe.StripeClient(key, max_network_retries=2)
        self.secret = webhook_secret
        if type(automatic_tax) is not bool: raise ValueError("Invalid tax mode")
        self.automatic_tax = automatic_tax
        if return_path not in ('/urano/v1/native/','/urano/v1/public/'):raise ValueError('Invalid return path')
        self.return_path=return_path
        if integration_identifier not in ("montara-jm-fkqzrcvt","montara-core-qwvkmhps"):raise ValueError("Invalid integration identifier")
        self.integration_identifier=integration_identifier
        if portal_configuration is not None and (not isinstance(portal_configuration,str) or not portal_configuration.startswith("bpc_")):
            raise ValueError("Invalid billing portal configuration")
        self.portal_configuration=portal_configuration

    def price(self, price):
        return self.client.v1.prices.retrieve(price).to_dict()

    def customer(self, owner, key):
        return self.client.v1.customers.create(
            {"metadata": {"montara_owner": owner}}, options={"idempotency_key": key}).to_dict()

    def subscriptions(self, customer):
        return [item.to_dict() for item in self.client.v1.subscriptions.list(
            {"customer": customer, "status": "all", "expand": ["data.latest_invoice"]}).auto_paging_iter()]

    def checkout(self, customer, price, origin, key):
        return self.client.v1.checkout.sessions.create({
            "mode": "subscription", "customer": customer,
            "integration_identifier": getattr(self,"integration_identifier","montara-jm-fkqzrcvt"),
            "line_items": [{"price": price, "quantity": 1}],
            "success_url": origin + getattr(self,"return_path","/urano/v1/native/") + "?checkout=returned",
            "cancel_url": origin + getattr(self,"return_path","/urano/v1/native/"),
            "allow_promotion_codes": False,
            **({"adaptive_pricing":{"enabled":False}} if getattr(self,"integration_identifier",None)=="montara-core-qwvkmhps" else {}),
            **({"automatic_tax": {"enabled": True},
                "customer_update": {"address": "auto"},
                "billing_address_collection": "required"} if self.automatic_tax else {}),
        }, options={"idempotency_key": key}).to_dict()

    def checkout_status(self, session):
        return self.client.v1.checkout.sessions.retrieve(session).to_dict()

    def portal(self, customer, origin):
        return self.client.v1.billing_portal.sessions.create(
            {"customer": customer, "return_url": origin + getattr(self,"return_path","/urano/v1/native/"),
             **({"configuration":self.portal_configuration} if self.portal_configuration else {})}).to_dict()

    def charge(self, charge_id):
        return self.client.v1.charges.retrieve(charge_id).to_dict()

    def event(self, body, signature):
        try:
            return self.sdk.Webhook.construct_event(body, signature, self.secret, tolerance=300).to_dict()
        except (ValueError, self.sdk.SignatureVerificationError) as exc:
            raise ValueError("Invalid Stripe event") from exc


class Billing:
    def __init__(self, path, provider, prices):
        if set(prices) != set(PUBLIC) or len(set(prices.values())) != len(PUBLIC):
            raise ValueError("Exactly three unique sandbox price IDs required")
        self.path, self.provider, self.prices = Path(path), provider, dict(prices)
        for plan, price_id in prices.items():
            price = provider.price(price_id)
            if (price.get("id") != price_id or price.get("livemode") is not False
                or price.get("active") is not True or price.get("currency") != "eur"
                or price.get("unit_amount") != PUBLIC[plan][1]
                or (price.get("recurring") or {}).get("interval") != "month"
                or (price.get("recurring") or {}).get("interval_count") != 1
                or (getattr(provider,"automatic_tax",False) and price.get("tax_behavior") != "exclusive")):
                raise ValueError("Configured price does not match the approved sandbox catalogue")
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS account(owner TEXT PRIMARY KEY,
                    customer TEXT UNIQUE, attempt TEXT, plan TEXT, checkout TEXT,
                    customer_key TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS event(id TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS verified_state(customer TEXT PRIMARY KEY,
                    snapshot TEXT NOT NULL, checked REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS risk_hold(customer TEXT PRIMARY KEY, event TEXT NOT NULL);

            """)

    def db(self):
        return sqlite3.connect(self.path, timeout=30)

    def _row(self, db, owner):
        return db.execute("SELECT customer,attempt,plan,checkout,customer_key FROM account WHERE owner=?",
                          (owner,)).fetchone()

    def _state(self, customer, *, core_cycle=False):
        if not customer:
            return {"subscription": "none", "paid": False, "plan": None}, False
        subs = self.provider.subscriptions(customer)
        relevant = [s for s in subs if s.get("status") not in ("canceled", "incomplete_expired")]
        if not relevant:
            return {"subscription":"none","paid":False,"plan":None}, False
        if len(relevant) != 1:
            return {"subscription":"review","paid":False,"plan":None}, True
        s = relevant[0]
        items = (s.get("items") or {}).get("data", [])
        price = items[0].get("price", {}).get("id") if len(items) == 1 and items[0].get("quantity") == 1 else None
        plan = next((p for p, v in self.prices.items() if v == price), None)
        invoice = s.get("latest_invoice") or {}
        paid = (s.get("livemode") is False and s.get("customer") == customer
                and s.get("status") == "active" and plan is not None
                and hasattr(invoice, "get") and invoice.get("status") == "paid"
                and invoice.get("currency") == "eur"
                and (invoice.get("amount_paid", 0) >= PUBLIC[plan][1]
                     or (invoice.get("billing_reason") == "subscription_update"
                         and type(invoice.get("amount_paid")) is int
                         and invoice["amount_paid"] >= 0)))
        state={"subscription":s.get("status"),"paid":bool(paid),"plan":plan}
        if core_cycle and paid:
            start=items[0].get("current_period_start",s.get("current_period_start"))
            end=items[0].get("current_period_end",s.get("current_period_end"))
            if type(start) is not int or type(end) is not int or not start<=time.time()<end:
                raise ValueError("Missing or expired verified Stripe billing period")
            state["cycle"]="stripe:"+str(start)
        return state, True

    def _refresh(self, db, customer):
        state = self._state(customer)[0]
        if db.execute("SELECT 1 FROM risk_hold WHERE customer=?", (customer,)).fetchone():
            state = {"subscription": "review", "paid": False, "plan": None}
        db.execute("INSERT INTO verified_state VALUES (?,?,?) ON CONFLICT(customer) DO UPDATE SET snapshot=excluded.snapshot,checked=excluded.checked",
                   (customer, json.dumps(state), time.time()))
        return state

    def status(self, owner):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._row(db, owner)
            if not row or not row[0]:
                return {"subscription":"none","paid":False,"plan":None,"managed":False}
            return {**self._refresh(db, row[0]), "managed":True}

    def managed_plan(self, owner):
        """Only linked sandbox customers. Never grant access from browser data.
        Webhooks refresh immediately; absent delivery falls back to Stripe after
        a bounded cache interval. Unlinked legacy accounts remain unchanged.
        """
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._row(db, owner)
            if not row or not row[0]:
                return None
            cached = db.execute("SELECT snapshot,checked FROM verified_state WHERE customer=?", (row[0],)).fetchone()
            state = json.loads(cached[0]) if cached and 0<=time.time()-cached[1]<=60 else self._refresh(db,row[0])
            return state["plan"] if state.get("paid") and state.get("plan") in PUBLIC else "free"

    def reconcile_core(self,owner,store):
        """Sandbox-only, trusted live provider read, serialized with webhook updates.
        Never grant from the Checkout return URL or the event payload.
        """
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row=self._row(db,owner)
            if not row or not row[0]:
                store.ensure_product_trial(owner)
            elif db.execute("SELECT 1 FROM risk_hold WHERE customer=?",(row[0],)).fetchone():
                store.set_product_entitlement(owner,"free","trial")
            else:
                state=self._state(row[0],core_cycle=True)[0]
                if state.get("paid") and state.get("plan") in PUBLIC:
                    store.set_product_entitlement(owner,state["plan"],state["cycle"])
                else:store.set_product_entitlement(owner,"free","trial")
        return store.product_plan(owner)

    def checkout(self, owner, plan, origin):
        if plan not in self.prices:
            raise ValueError("Unknown public plan")
        # Persist keys before network writes, so retries reuse the same Stripe request.
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO account(owner,customer_key) VALUES (?,?)",
                       (owner, uuid.uuid4().hex))
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            customer, attempt, old_plan, session, key = self._row(db, owner)
            if not customer:
                c = self.provider.customer(owner, key)
                if c.get("livemode") is not False:
                    raise ValueError("Non-test customer")
                customer = c["id"]
                db.execute("UPDATE account SET customer=? WHERE owner=?", (customer, owner))
            if self._state(customer)[1]:
                raise Conflict("Manage your existing subscription in the customer portal")
            if session:
                current = self.provider.checkout_status(session)
                if current.get("status") == "open":
                    if plan != old_plan:
                        raise Conflict("An open checkout already exists for another plan")
                    return secure_url(current["url"], "checkout.stripe.com")
                terminal = current.get("status") == "complete" and any(
                    sub.get("id") == current.get("subscription") and
                    sub.get("status") in ("canceled", "incomplete_expired")
                    for sub in self.provider.subscriptions(customer))
                if current.get("status") != "expired" and not terminal:
                    raise Conflict("Checkout is being processed; check your account")
                db.execute("UPDATE account SET attempt=NULL,plan=NULL,checkout=NULL WHERE owner=?", (owner,))
                attempt = None
            if attempt and old_plan != plan:
                raise Conflict("Retry the pending checkout before selecting another plan")
            if not attempt:
                attempt = uuid.uuid4().hex
                db.execute("UPDATE account SET attempt=?,plan=? WHERE owner=?", (attempt, plan, owner))
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            customer, attempt, old_plan, session, key = self._row(db, owner)
            if old_plan != plan or not attempt:
                raise Conflict("Checkout changed; retry")
            if self._state(customer)[1]:
                raise Conflict("Manage your existing subscription in the customer portal")
            result = (self.provider.checkout_status(session) if session
                      else self.provider.checkout(customer, self.prices[plan], origin, attempt))
            if result.get("livemode") is not False or result.get("customer") != customer:
                raise ValueError("Unexpected checkout owner or mode")
            if result.get("status") != "open":
                raise Conflict("Checkout is no longer open")
            url = secure_url(result["url"], "checkout.stripe.com")
            db.execute("UPDATE account SET checkout=? WHERE owner=?", (result["id"], owner))
            return url

    def portal(self, owner, origin):
        with self.db() as db:
            row = self._row(db, owner)
        if not row or not row[0]:
            raise ValueError("A Stripe customer is not yet associated with this account")
        return secure_url(self.provider.portal(row[0], origin)["url"], "billing.stripe.com")

    def webhook(self, body, signature):
        event = self.provider.event(body, signature)
        if event.get("livemode") is not False:
            raise ValueError("Non-test event rejected")
        if event.get("type") not in EVENTS:
            return
        # Never grant from event payloads; read the provider's current state
        # under the same database lock. A stale event cannot resurrect access.
        obj = event["data"]["object"]
        customer = obj.get("customer")
        if event["type"] in RISK_EVENTS:
            charge_id = obj.get("id") if event["type"] == "charge.refunded" else obj.get("charge")
            if not isinstance(charge_id,str) or not charge_id.startswith("ch_"):
                raise ValueError("Invalid risk event charge")
            charge = self.provider.charge(charge_id)
            if charge.get("livemode") is not False or charge.get("id") != charge_id:
                raise ValueError("Invalid risk charge")
            customer = charge.get("customer")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            owner=db.execute("SELECT owner FROM account WHERE customer=?", (customer,)).fetchone()
            if not owner:return
            if db.execute("SELECT 1 FROM event WHERE id=?", (event["id"],)).fetchone():
                return owner[0]
            if event["type"] in RISK_EVENTS:
                # Conservative sandbox review; never delete an owner's media.
                db.execute("INSERT OR IGNORE INTO risk_hold VALUES (?,?)",(customer,event["id"]))
            self._refresh(db, customer)
            if event["type"] == "checkout.session.expired":
                db.execute("UPDATE account SET attempt=NULL,plan=NULL,checkout=NULL WHERE customer=? AND checkout=?",
                           (customer, obj.get("id")))
            db.execute("INSERT INTO event VALUES (?)", (event["id"],))
            return owner[0]


def commercial_blueprint(sessions, origin, billing):
    bp = Blueprint("commercial_sandbox", __name__, url_prefix=PREFIX)

    def owner(write=False):
        if request.host_url.rstrip("/") != origin:
            return None, (jsonify(error="Trusted HTTPS origin required"), 403)
        session = sessions.verify(request.cookies.get(SESSION_COOKIE))
        if session is None:
            return None, (jsonify(error="Authentication required"), 401)
        if write and (request.headers.get("Origin") != origin or
                      not session.matches_csrf(request.headers.get("X-Urano-CSRF"))):
            return None, (jsonify(error="Invalid origin or CSRF"), 403)
        return session.owner_id, None

    @bp.get("/plans")
    def plans():
        return jsonify(mode="sandbox", catalogue_version=VERSION,
                       plans=[PLANS[k].public() for k in PUBLIC], trial=PLANS["free"].public())

    @bp.get("/account")
    def account():
        oid, error = owner()
        if error:
            return error
        try:
            return jsonify(mode="sandbox", **billing.status(oid))
        except Exception:
            return jsonify(error="Billing temporarily unavailable"), 503

    @bp.post("/checkout")
    def checkout():
        oid, error = owner(True)
        if error:
            return error
        data = request.get_json(silent=True)
        plan = data.get("plan") if isinstance(data, dict) else None
        if not isinstance(plan, str) or set(data) != {"plan"}:
            return jsonify(error="Select a public plan"), 400
        try:
            return jsonify(url=billing.checkout(oid, plan, origin))
        except Conflict as exc:
            return jsonify(error=str(exc)), 409
        except ValueError:
            return jsonify(error="Invalid billing request"), 400
        except Exception:
            return jsonify(error="Billing temporarily unavailable"), 503

    @bp.post("/portal")
    def portal():
        oid, error = owner(True)
        if error:
            return error
        try:
            return jsonify(url=billing.portal(oid, origin))
        except ValueError:
            return jsonify(error="Invalid billing request"), 400
        except Exception:
            return jsonify(error="Billing temporarily unavailable"), 503

    @bp.post("/webhook")
    def webhook():
        if request.host_url.rstrip("/") != origin:
            return jsonify(error="Trusted HTTPS origin required"), 403
        try:
            billing.webhook(request.get_data(), request.headers.get("Stripe-Signature", ""))
        except ValueError:
            return jsonify(error="Invalid Stripe event"), 400
        except Exception:
            return jsonify(error="Billing temporarily unavailable"), 503
        return jsonify(received=True)

    return bp
