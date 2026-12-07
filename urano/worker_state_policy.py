"""Portable Owner state identity for trusted Linux worker storage.

Google, Cloudflare, VM provider and vCPU count never appear in the policy.
The Linux systemd executor maps the stable logical Owner key to a dedicated
StateDirectory; other executors can implement the same identity differently.

This is a namespace, not an encryption mechanism. Only the privileged broker
is allowed to ask systemd to mount or change ownership of the directory.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

from urano.project_catalog import ProjectCatalog


from urano.h4_instance import H4Instance


JM_OWNER_NAMESPACE = "montara-h4-jmlab-owners-v1"
JM_LEGACY_ENV = "MONTARA_JM_LEGACY_OWNER_DIRS"


def owner_state_directory(owner_id: str, *, instance=H4Instance()) -> str:
    """Stable systemd StateDirectory identifier for one verified Owner."""
    owner=ProjectCatalog._principal(owner_id)
    if not isinstance(owner,str) or len(owner)>256:
        raise ValueError("Invalid Owner state namespace")
    digest=hashlib.sha256(owner.encode("utf-8")).hexdigest()[:40]
    name = instance.state_prefix + digest
    # Opt-in only at coordinated JM activation. The operator freezes existing
    # directory names once; newly enrolled identities share ONLY the JM
    # namespace, not a writable global /var/lib/private. Never use user input
    # for an environment path or use filesystem discovery in the web portal.
    if instance.name == "jmlab" and JM_LEGACY_ENV in os.environ:
        raw = os.environ[JM_LEGACY_ENV]
        legacy = raw.split(",") if raw else []
        if len(legacy) != len(set(legacy)) or any(
            not re.fullmatch(instance.state_prefix + r"[a-f0-9]{40}", entry)
            for entry in legacy
        ):
            raise ValueError("Invalid operator JM legacy Owner set")
        if name not in legacy:
            return JM_OWNER_NAMESPACE + "/" + name
    return name


def require_writable_owner_state(owner_id: str, *, instance=H4Instance(),
                                 private_base=Path("/var/lib/private")):
    """Trusted broker admission: fail before spawning if its mount is RO.

    The filesystem itself enforces write permissions; no remount or
    privilege escalation. For a fresh namespaced Owner, verify the dedicated
    parent, which must already have been provisioned by the operator.
    """
    relative = Path(owner_state_directory(owner_id, instance=instance))
    root = private_base / relative
    parent = root.parent
    if len(relative.parts) == 2:
        if (parent.is_symlink() or not parent.is_dir() or
                parent.stat().st_uid != 0 or parent.stat().st_mode & 0o022):
            raise RuntimeError("JM Owner namespace unavailable")
        if os.statvfs(parent).f_flag & os.ST_RDONLY:
            raise RuntimeError("JM Owner namespace is read-only")
    if root.is_symlink():
        raise RuntimeError("Linked private Owner state")
    if root.exists():
        if not root.is_dir() or os.statvfs(root).f_flag & os.ST_RDONLY:
            raise RuntimeError("Private Owner state not writable")
    return root
