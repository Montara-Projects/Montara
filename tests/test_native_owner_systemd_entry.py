"""Supervisor entry contracts without changing the running GCP Owner worker.

The same arguments are passed by the existing operator-controlled broker;
none may be supplied or overridden by a browser or project payload.
"""
from __future__ import annotations

import subprocess

import json
import os
import tempfile
import unittest
from pathlib import Path

from urano.native_owner_systemd_entry import (
    NativeSystemdOwnerError,
    _H4_ENGINE_REVISION,
    trusted_native_worker_args,
)

UNIT = "montara-i24-job-" + "a" * 32
WORKSPACE = "f3d5c945-2f14-49bf-b074-ff9ba1deacb7"
OWNER = "montara-owner-" + "9" * 40


class NativeSystemdReleasePinTests(unittest.TestCase):
    def test_h4_worker_pinned_engine_matches_released_gitlink(self):
        # Gitlink is committed with the portal, not an unreviewed runtime branch.
        root = Path(__file__).resolve().parents[1]
        actual = subprocess.check_output(
            ["git", "-C", str(root), "ls-tree", "HEAD", "engine"], text=True,
        ).strip()
        self.assertEqual(
            actual,
            "160000 commit " + _H4_ENGINE_REVISION + "\tengine",
            "H4 Owner worker must advertise the exact Engine pinned by this release",
        )


class NativeSystemdOwnerArgsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="montara-systemd-contract-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.run = self.base / "run"
        self.run.mkdir()
        self.runtime = self.run / UNIT
        self.runtime.mkdir(mode=0o700)
        self.state = self.base / OWNER
        self.state.mkdir(mode=0o700)
        self.argv = [
            "/opt/montara-engine", UNIT, WORKSPACE, "4",
            "--jm-bundle", "/opt/montara-jm",
            "--private-proxy-limit-mib", "2048",
        ]

    def validate(self, argv=None, state=None, runtime=None, **kwargs):
        return trusted_native_worker_args(
            self.argv if argv is None else argv,
            state_directory=str(self.state) if state is None else state,
            runtime_root=self.runtime if runtime is None else runtime,
            runtime_base=self.run, **kwargs,
        )

    def test_exact_operator_invocation_and_existing_broker_ready_identity(self):
        state, runtime, uuid, generation, quota = self.validate()
        self.assertEqual(state, self.state)
        self.assertEqual(runtime, self.runtime)
        self.assertEqual(uuid, WORKSPACE)
        self.assertEqual(generation, 4)
        self.assertEqual(quota, 2048)
        without_optional = self.validate(self.argv[:6])
        self.assertEqual(without_optional[-1], 256)

    def test_untrusted_script_paths_or_worker_ids_are_rejected(self):
        bad = [
            (0, "/tmp/evil-engine"),
            (1, "montara-i24-job-" + "!" * 32),
            (2, "owner-a-draft"),
            (2, "../../other-user"),
            (3, "0"),
            (3, "-1"),
            (3, "abc"),
            (4, "--other-flag"),
            (5, "/opt/foreign-jm"),
            (6, "--exec"),
            (7, "4097"),
            (7, "0"),
        ]
        for position, value in bad:
            with self.subTest(position=position, value=value):
                args = list(self.argv)
                args[position] = value
                with self.assertRaises(NativeSystemdOwnerError):
                    self.validate(args)

    def test_legacy_synthetic_worker_argument_shapes_are_rejected(self):
        for args in ([], self.argv[:3], self.argv[:5],
                     [*self.argv, "--extra", "1"]):
            with self.subTest(args=args):
                with self.assertRaises(NativeSystemdOwnerError):
                    self.validate(args)

    def test_state_directory_must_be_unique_and_private(self):
        for state in ("", str(self.state) + ":" + str(self.state),
                      str(self.base), "/tmp/foreign",
                      "/var/lib/montara-owner-" + "!" * 40):
            with self.subTest(state=state):
                with self.assertRaises(NativeSystemdOwnerError):
                    self.validate(state=state)
        self.state.chmod(0o755)
        with self.assertRaises(NativeSystemdOwnerError):
            self.validate()
        self.state.chmod(0o700)

    def test_linked_state_directory_is_rejected(self):
        link = self.base / ("montara-owner-" + "8" * 40)
        link.symlink_to(self.state, target_is_directory=True)
        with self.assertRaises(NativeSystemdOwnerError):
            self.validate(state=str(link))

    def test_canonical_systemd_private_state_symlink_is_allowed(self):
        # Matches DynamicUser: /var/lib/<name> -> private/<name>.
        name = "montara-owner-" + "b" * 40
        private = self.base / "private"
        private.mkdir()
        dest = private / name
        dest.mkdir(mode=0o700)
        link = self.base / name
        link.symlink_to(Path("private") / name, target_is_directory=True)
        data = self.validate(
            state=str(link), systemd_state_parent=self.base,
            systemd_link_uid=os.getuid())
        self.assertEqual(data[0], dest)
        link.unlink()
        link.symlink_to(self.state, target_is_directory=True)
        with self.assertRaises(NativeSystemdOwnerError):
            self.validate(state=str(link),
                          systemd_state_parent=self.base,
                          systemd_link_uid=os.getuid())

    def test_runtime_directory_and_permissions_are_fixed_to_unit(self):
        other = self.run / ("montara-i24-job-" + "b" * 32)
        other.mkdir(mode=0o700)
        with self.assertRaises(NativeSystemdOwnerError):
            self.validate(runtime=other)
        self.runtime.chmod(0o777)
        with self.assertRaises(NativeSystemdOwnerError):
            self.validate()
        self.runtime.chmod(0o700)


if __name__ == "__main__":
    unittest.main()

class NativeRuntimeBundleRelationshipTests(unittest.TestCase):
    def test_old_engine_link_rejected_and_exact_link_accepted(self):
        import sys
        from urano.native_owner_systemd_entry import prepare_native_owner_runtime, _REQUIRED_SITE
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory).resolve();engine=base/'engine';jm=base/'jm';old=base/'old'
            for path in (engine/'engine',engine/'site',jm,old):path.mkdir(parents=True,exist_ok=True)
            for package in _REQUIRED_SITE:(engine/'site'/package).mkdir()
            (jm/'app.py').write_text('# synthetic runtime relationship fixture')
            (jm/'mixer').mkdir()
            for name in ('jam_app.py','jam_mix_pipeline.py'):
                (jm/'mixer'/name).write_text('# pinned mixer fixture')
            (jm/'engine').symlink_to(old,target_is_directory=True)
            with self.assertRaises(NativeSystemdOwnerError):
                prepare_native_owner_runtime(engine_root=engine,jm_root=jm,proxy_limit_mib=256)
            (jm/'engine').unlink();(jm/'engine').symlink_to(engine/'engine',target_is_directory=True)
            previous=list(sys.path);environment=dict(os.environ)
            try:
                prepare_native_owner_runtime(engine_root=engine,jm_root=jm,proxy_limit_mib=256)
                self.assertIn(str(engine/'engine'),sys.path)
            finally:
                sys.path[:]=previous;os.environ.clear();os.environ.update(environment)


def test_mounted_engine_revision_uses_trusted_release_not_stale_constant(tmp_path):
    from urano.native_owner_systemd_entry import mounted_engine_revision
    jm=tmp_path/'jm';bundle=tmp_path/'bundle'
    jm.mkdir();bundle.mkdir();(bundle/'engine').mkdir()
    (jm/'engine').symlink_to(bundle/'engine')
    manifest=jm/'montara-jm-bundle.json'
    doc={'schema':1,'editor_commit':'a'*40,'engine_commit':'b'*40,
         'mixer_commit':'c'*40,'private_proxy_limit_mib':2048,'patched_resumable_sha256':'d'*64}
    manifest.write_text(json.dumps(doc))
    assert mounted_engine_revision(jm,bundle,2048,trusted_uid=os.getuid())=='b'*40
    manifest.chmod(0o666)
    import pytest
    with pytest.raises(NativeSystemdOwnerError):mounted_engine_revision(jm,bundle,2048,trusted_uid=os.getuid())
