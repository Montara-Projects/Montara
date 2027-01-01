import hashlib
import hmac
import json
import time

from threading import Thread
from unittest.mock import Mock
from urllib.parse import urlencode

from montara_core.api.authenticated import create_authenticated_server
from montara_core.application.identity import AuthenticationService
from montara_core.application.projects import ProjectService
from montara_core.application.jobs import JobService
from montara_core.bootstrap.core import CoreServices

from montara_core.adapters.sqlite_email_credentials import SQLiteEmailCredentials
from montara_core.adapters.sqlite_auth_limits import SQLiteAuthLimits
from montara_core.application.public_auth import PublicEmailAuth
from montara_core.api.public_auth import PublicAuthBoundary

from urano.commercial import Billing, StripeSandbox
from urano.modular_core_preview import build_local_preview

from test_commercial import Fake, PRICES
from test_modular_product_authority import setup
from test_modular_core_preview import (
    FixtureProvider, ORIGIN, WEB, ACCOUNT, get, post
)


def test_email_stripe_owner_lifecycle(tmp_path):
    store, now, account = setup(tmp_path)

    fake = Fake()
    sdk = StripeSandbox(
        "rk_test_unit_fixture",
        "whsec_unit_fixture",
    )
    fake.event = sdk.event

    billing = Billing(
        tmp_path / "billing.sqlite",
        fake,
        PRICES,
    )

    provider = FixtureProvider()
    auth = AuthenticationService(store, provider)

    credentials = SQLiteEmailCredentials(
        tmp_path / "auth.sqlite"
    )

    limits = SQLiteAuthLimits(
        tmp_path / "auth.sqlite"
    )

    mailer = Mock()

    public = PublicAuthBoundary(
        PublicEmailAuth(
            auth, credentials, limits, mailer
        )
    )

    services = CoreServices(
        ProjectService(store),
        JobService(store),
        None, None, store,
    )

    server = create_authenticated_server(
        0, ORIGIN, services, auth,
        public_auth=public,
    )

    thread = Thread(
        target=server.serve_forever,
        daemon=True,
    )
    thread.start()

    try:
        app = build_local_preview(
            WEB, ORIGIN,
            auth=auth,
            core_server=server,
            plan_resolver=lambda _: None,
            product_store=store,
            product_billing=billing,
            email_auth=True,
        )

        a = app.test_client()
        b = app.test_client()
        guest = app.test_client()

        email = "stripe-v8@example.com"
        password = "Montara-stripe-2027!"

        assert post(a, "/auth/register", {
            "email": email,
        }).status_code == 202

        token = mailer.send_verification.call_args.args[1]

        assert post(a, "/auth/verify-email", {
            "token": token,
            "password": password,
        }).status_code == 200

        assert post(a, "/auth/email-login", {
            "email": email,
            "password": password,
        }).status_code == 200

        me = get(a, "/api/me").json
        owner = me["account_id"]
        ctx = me["session_context"]

        state, code = provider.issue(
            get(b, "/auth/login").location,
            "other-google-owner",
        )

        assert get(
            b,
            "/auth/callback?" + urlencode({
                "state": state,
                "code": code,
            }),
        ).status_code == 303

        other = get(b, "/api/me").json
        assert other["account_id"] != owner

        # Initialize entitlements through the authenticated
        # commercial account boundary.
        initial = get(a, ACCOUNT)
        assert initial.status_code == 200, initial.data
        assert initial.json["plan"]["id"] == "free"

        other_initial = get(b, ACCOUNT)
        assert other_initial.status_code == 200
        assert other_initial.json["plan"]["id"] == "free"

        assert store.product_plan(owner) == "free"
        assert store.product_plan(other["account_id"]) == "free"

        prefix = "/api/product/billing"

        checkout = {
            "plan": "starter",
            "session_context": ctx,
        }

        assert post(
            guest, prefix + "/checkout", checkout
        ).status_code == 401

        assert post(
            a, prefix + "/checkout",
            {
                **checkout,
                "owner_id": other["account_id"],
            },
        ).status_code == 400

        assert post(
            a, prefix + "/checkout", checkout
        ).status_code == 200

        assert store.product_plan(owner) == "free"

        customer = "cus_" + owner
        start = int(time.time()) - 100

        sub = dict(
            id="sub_email_v8",
            livemode=False,
            customer=customer,
            status="active",
            items=dict(data=[dict(
                price=dict(id="price_starter"),
                quantity=1,
                current_period_start=start,
                current_period_end=start + 2592000,
            )]),
            latest_invoice=dict(
                status="paid",
                amount_paid=1499,
                currency="eur",
            ),
        )

        fake.subs[customer] = [sub]

        def event(n, kind, valid=True):
            body = json.dumps(dict(
                id="evt_email_" + str(n),
                object="event",
                livemode=False,
                type=kind,
                data={"object": {"customer": customer}},
            )).encode()

            timestamp = int(time.time())

            signature = hmac.new(
                sdk.secret.encode(),
                str(timestamp).encode() + b"." + body,
                hashlib.sha256,
            ).hexdigest()

            if not valid:
                signature = "0" * 64

            return a.post(
                prefix + "/webhook",
                base_url=ORIGIN,
                data=body,
                content_type="application/json",
                headers={
                    "Stripe-Signature":
                    f"t={timestamp},v1={signature}"
                },
            )

        assert event(
            1, "invoice.paid", False
        ).status_code == 400

        assert store.product_plan(owner) == "free"

        assert event(
            1, "invoice.paid"
        ).status_code == 200

        assert store.product_plan(owner) == "starter"

        assert get(a, ACCOUNT).json["plan"]["id"] == "starter"
        assert get(b, ACCOUNT).json["plan"]["id"] == "free"

        # Repeticion del webhook.
        assert event(
            1, "invoice.paid"
        ).status_code == 200

        # Cambio de tarifa.
        sub["items"]["data"][0]["price"]["id"] = "price_plus"
        sub["latest_invoice"]["amount_paid"] = 2999

        assert event(
            2, "invoice.paid"
        ).status_code == 200

        assert store.product_plan(owner) == "plus"
        assert store.product_plan(other["account_id"]) == "free"

        # Impago.
        sub["status"] = "past_due"

        assert event(
            3, "invoice.payment_failed"
        ).status_code == 200

        assert store.product_plan(owner) == "free"

        # Recuperacion del pago.
        sub["status"] = "active"

        assert event(
            4, "invoice.paid"
        ).status_code == 200

        assert store.product_plan(owner) == "plus"

        # Cancelacion.
        sub["status"] = "canceled"

        assert event(
            5, "customer.subscription.deleted"
        ).status_code == 200

        assert store.product_plan(owner) == "free"
        assert store.product_plan(other["account_id"]) == "free"

    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
