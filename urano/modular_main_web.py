"""Dedicated MAIN web composition."""

from urano.modular_core_preview import _build_web

ORIGIN = "https://montara.media"


def build_main_web(
    web_root,
    *,
    auth,
    core_server,
    product_store,
    product_billing,
):
    if product_store is None:
        raise ValueError("MAIN product authority required")

    if product_billing is None:
        raise ValueError("MAIN billing authority required")

    if auth._admitted is not None:
        raise ValueError("Pilot authentication forbidden")

    return _build_web(
        web_root,
        ORIGIN,
        auth=auth,
        core_server=core_server,
        plan_resolver=product_store.product_plan,
        product_store=product_store,
        product_billing=product_billing,
        email_auth=True,
        production=True,
    )
