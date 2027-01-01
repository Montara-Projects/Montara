from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from urano.worker_dispatch import dispatch_worker


@pytest.fixture
def claim():
    return SimpleNamespace(
        kind="mixer",
        attempt=SimpleNamespace(
            id=str(uuid4())
        ),
    )


def test_independent_dispatch(
    monkeypatch, tmp_path, claim
):

    peer = object()
    store = Mock()
    publish = Mock()
    legacy = Mock()

    @contextmanager
    def independent(attempt):

        assert attempt == claim.attempt.id
        yield peer

    monkeypatch.setattr(
        "urano.worker_dispatch.independent_enabled",
        lambda claim: True,
    )

    monkeypatch.setattr(
        "urano.independent_worker_request.publish_authorized_request",
        publish,
    )

    monkeypatch.setattr(
        "urano.independent_worker_adapter.independent_worker",
        independent,
    )

    monkeypatch.setattr(
        "urano.modular_product_worker.isolated_worker",
        legacy,
    )

    with dispatch_worker(
        store, claim, tmp_path / "job"
    ) as worker:

        assert worker is peer

    publish.assert_called_once_with(store, claim)
    legacy.assert_not_called()


def test_independent_failure_no_fallback(
    monkeypatch, tmp_path, claim
):

    legacy = Mock()

    @contextmanager
    def failed(attempt):

        raise RuntimeError("Worker unavailable")
        yield

    monkeypatch.setattr(
        "urano.worker_dispatch.independent_enabled",
        lambda claim: True,
    )

    monkeypatch.setattr(
        "urano.independent_worker_request.publish_authorized_request",
        Mock(),
    )

    monkeypatch.setattr(
        "urano.independent_worker_adapter.independent_worker",
        failed,
    )

    monkeypatch.setattr(
        "urano.modular_product_worker.isolated_worker",
        legacy,
    )

    with pytest.raises(
        RuntimeError,
        match="Worker unavailable",
    ):

        with dispatch_worker(
            Mock(), claim, tmp_path / "job"
        ):
            pass

    legacy.assert_not_called()
