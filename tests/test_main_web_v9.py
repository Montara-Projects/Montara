from pathlib import Path
from unittest.mock import Mock

import pytest

from urano.modular_main_web import build_main_web
from urano.modular_core_preview import _build_web

WEB = Path(__file__).resolve().parents[1] / "web"


@pytest.mark.parametrize("origin", [
    "https://evil.test",
    "http://montara.media",
    "https://montara.media:8443",
    "https://montara.media/path",
    "https://montara.test",
])
def test_invalid_origin(origin):
    with pytest.raises(ValueError):
        _build_web(
            WEB,
            origin,
            auth=Mock(),
            core_server=Mock(),
            plan_resolver=lambda owner: None,
            production=True,
        )


def test_missing_product():
    with pytest.raises(ValueError, match="product"):
        build_main_web(
            WEB,
            auth=Mock(),
            core_server=Mock(),
            product_store=None,
            product_billing=Mock(),
        )


def test_missing_billing():
    with pytest.raises(ValueError, match="billing"):
        build_main_web(
            WEB,
            auth=Mock(),
            core_server=Mock(),
            product_store=Mock(),
            product_billing=None,
        )


def test_pilot_rejected():
    auth = Mock()
    auth._admitted = {"pilot"}

    with pytest.raises(ValueError, match="Pilot"):
        build_main_web(
            WEB,
            auth=auth,
            core_server=Mock(),
            product_store=Mock(),
            product_billing=Mock(),
        )
