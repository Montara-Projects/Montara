"""I26 isolated root service for a private, lab-only systemd Engine broker.

Only allows trusted OS peer identity and a *fixed synthetic* project. No HTTP,
arbitrary units, paths, shell fragments or user-supplied owner/project.
No production Owner integration until UID, IPC and project grant are hardened.
"""
from __future__ import annotations

import argparse
import json
import os
import pwd
import re
import socket
import select
import sqlite3
import stat
import stat
import subprocess
import time
import threading
from functools import wraps
from concurrent.futures import ThreadPoolExecutor, Future
from pathlib import Path

from urano.private_owner_admission import verify_owner_and_project,OwnerAdmissionDenied
from urano.private_stage_owner_admission import verify_stage_owner_request,ReadOnlyOwnerCatalog
from urano.private_stage_snapshot_bridge import trusted_stage_snapshot
from urano.private_stage_unix_transport import SystemdUnixStageTransport
from urano.private_engine_route_contract import PrivateEngineRouteDenied
from urano.private_editor_connect_admission import verify_editor_connect_request
from urano.private_editor_fd_handoff import (
    EditorFdLease, open_verified_editor_socket, send_editor_fd
)
from urano.native_owner_broker_policy import trusted_operator_worker_script
from urano.job_recovery_ledger import JobRecoveryLedger,BusyOwner,StaleJob
from urano.owner_shutdown_barrier import guarded_owner_start
from urano.restricted_broker_ipc import authenticate_peer,parse_stop
from urano.restricted_systemd_broker import (
    RestrictedTargetControl,expected_cgroup,fixed_launch_properties,UnverifiedTarget,
    WorkerResourceProfile
)

from urano.h4_owner_preflight import OWNER_MOUNT, OWNER_SOCKET as H4_OWNER_SOCKET, PROBE, broker_identity

from urano.h4_instance import H4Instance

OWNER="i26-demo-owner"
PROJECT="i26-demo-project"
SOCKET=Path("/run/montara-i26-broker/control.sock")
OWNER_SOCKET=Path("/run/montara-i27-admission/control.sock")
LEDGER=Path("/var/lib/montara-i26-broker/jobs.sqlite3")
H4_SOCKET=Path("/run/montara-h4-broker/control.sock")
H4_LEDGER=Path("/var/lib/montara-h4-broker/jobs.sqlite3")


def operator_broker_namespace(*, isolated_h4: bool, owner_db_root: str | None,
                              worker_script: str | None,
                              jm_bundle: str | None, instance=H4Instance()):
    """Resolve ONE operator-pinned IPC namespace. Never accept browser paths."""
    if type(isolated_h4) is not bool:
        raise ValueError("Invalid operator broker mode")
    if isolated_h4:
        if (owner_db_root != str(instance.mount)
                or worker_script != instance.worker_script
                or jm_bundle is None):
            raise ValueError("H4 requires its exact private namespace")
        return instance.broker_socket, instance.owner_socket, instance.ledger
    if instance.name:
        raise ValueError("Instance requires isolated H4 mode")
    return SOCKET,OWNER_SOCKET,LEDGER
READY_FILE="ready.json"


def cmd(args,timeout=12):
    return subprocess.run(args,check=True,capture_output=True,text=True,timeout=timeout)


class SystemdDirect:
    def show(self,unit):
        expected_cgroup(unit)
        r=cmd(["/usr/bin/systemctl","--system","show",unit+".service",
               "-p","LoadState","-p","SubState",
               "-p","ActiveState","-p","ControlGroup","-p","MainPID",
               "-p","MemoryMax","-p","TasksMax"])
        return dict(line.split("=",1) for line in r.stdout.splitlines() if "=" in line)

    def stop_exact(self,unit):
        expected_cgroup(unit)
        cmd(["/usr/bin/systemctl","--system","stop","--no-block",unit+".service"])


_OWNER_LOCK_GUARD=threading.Lock()

def serialized_owner_operation(function):
    @wraps(function)
    def call(self,owner_id=OWNER,*args,**kwargs):
        with _OWNER_LOCK_GUARD:
            if not hasattr(self,'_owner_operation_locks'):self._owner_operation_locks={}
            lock=self._owner_operation_locks.setdefault(owner_id,threading.RLock())
        with lock:return function(self,owner_id,*args,**kwargs)
    return call


class DemoBroker:
    def __init__(self,bundle,*,jm_bundle=None,resources=None,private_preview_limit_mib=256,worker_script=None,ledger_path=None,instance=H4Instance(),private_media_factory=None):
        self.bundle=Path(bundle)
        if private_media_factory is not None and (instance.name!='jmlab' or not callable(private_media_factory)):
            raise ValueError('R2 lifecycle is restricted to operator-configured LAB-JM')
        self.private_media_factory=private_media_factory
        # Only an operator-selected, root-owned script may enter this
        # existing systemd worker launcher; never a browser value.
        self.worker_script=trusted_operator_worker_script(
            worker_script, jm_bundle=jm_bundle, instance=instance)
        self.jm_bundle=Path(jm_bundle) if jm_bundle is not None else None
        from urano.jm_private_proxy_overlay import private_proxy_limit_mib
        self.private_preview_limit_mib=private_proxy_limit_mib(private_preview_limit_mib)
        self.resources=resources if resources is not None else WorkerResourceProfile()
        self.ledger=JobRecoveryLedger(LEDGER if ledger_path is None else ledger_path, instance=instance)
        self.control=RestrictedTargetControl(self.ledger,SystemdDirect())
        # Recover ONLY exact I24 names recorded before a crash. No TTL.
        for orphan in self.ledger.recover_after_restart():
            if self.ledger.target_for_trusted(orphan) is None:
                continue  # fail closed, owner is still fenced
            try:
                if self.control.stop_verified(orphan):
                    self.ledger.confirm_stopped(
                        self.ledger.request_stop(orphan),verified_cgroup_empty=True)
            except Exception:
                pass  # retain orphaned/stopping state; deny new launch

    @serialized_owner_operation
    def media_owner(self,owner_id,project_id,generation,action,references):
        # This existing FD grant independently checks ledger generation,
        # cgroup, PID, socket ownership and SO_PEERCRED. Close the proof FD:
        # media data never travels over the broker control socket.
        proof=self.editor_connect_owner(owner_id,project_id,generation)
        started=time.monotonic()
        try:
            media=self.owner_media(owner_id,project_id,validate_catalogue=action!='hydrate')
            if media is None:raise RuntimeError('Private cloud storage not configured')
            if action=='quota-selection':
                if self.ledger.instance.name!='jmlab' or not references:
                    raise ValueError('Private quota selection restricted to LAB-JM')
                from urano.commercial_r2_usage import selected_bytes
                with media.workspace_lock():
                    return dict(ok=True,selected_bytes=selected_bytes(media,references))
            if action in ('quota-inventory','quota-admission'):
                if self.ledger.instance.name!='jmlab' or references:
                    raise ValueError('Private quota inventory is restricted to LAB-JM')
                from urano.commercial_r2_inventory import inventory_private_r2
                from urano.commercial_storage import occupied
                with media.workspace_lock():
                    remote=inventory_private_r2(media._client,media._bucket,project_id,object_projects={})
                    if action=='quota-admission':
                        from urano.commercial_r2_usage import allocated_bytes
                        usage=allocated_bytes(media._root,remote,media._catalogue())
                        return dict(ok=True,remote_bytes=remote.total,remote_objects=remote.objects,**usage)
                    local=occupied(media._root)
                # Separate counts deliberately: mirrored files must not be
                # charged twice. This observation is not a reservation.
                return dict(ok=True,remote_bytes=remote.total,remote_objects=remote.objects,
                            local_reserved_bytes=local,reconciliation_required=True)

            if action=='retire-project':
                if len(references)!=1:raise ValueError('One retired project required')
                supplied=Path(references[0])
                relative=str(supplied.relative_to(media._root)) if supplied.is_absolute()else str(supplied)
                return dict(ok=True,**media.retire_project(relative))
            paths=[]
            active_project=None
            for value in references:
                if value.startswith('@read:'):
                    if action!='hydrate':raise ValueError('Read selection cannot archive or retire')
                    paths.extend(media.read_operation_paths(value[6:]))
                    continue
                if value=='@active':
                    settings=media._root/'config.json'
                    if settings.is_symlink():raise ValueError('Linked project configuration')
                    selected=json.loads(settings.read_text()).get('last_project_path') if settings.exists()else None
                    if selected:
                        selected_path=Path(selected)
                        relative=str(selected_path.relative_to(media._root))
                        paths.append(media._media_path(relative))
                        active_project=str(paths[-1])
                    continue
                supplied=Path(value)
                relative=str(supplied.relative_to(media._root)) if supplied.is_absolute()else value
                paths.append(media.referenced_media_path(relative))
            if action=='hydrate':
                result=media.hydrate_workspace(paths)
                # hydrate_workspace already assigns each restored file and
                # its parents to the verified private root's DynamicUser.
                # Verify that identity here; do not scan/re-chown every warm
                # catalogue entry for each track, poll or result request.
                unit=self.ledger.target_for_trusted(self.ledger.unverified_for_owner(owner_id)[0])
                runtime=Path('/run')/unit
                uid,gid=runtime.stat().st_uid,runtime.stat().st_gid
                if uid<=0 or uid!=media._root.stat().st_uid:raise ValueError('Owner filesystem identity mismatch')
                import logging
                logging.getLogger('montara.private_media').info(
                    'PRIVATE_MEDIA_RECOVERY files=%d bytes=%d elapsed_ms=%.1f',
                    result['files'],result['bytes'],(time.monotonic()-started)*1000)
                return dict(ok=True,**result,**({'active_project':active_project} if active_project else {}))
            if action!='archive':raise ValueError('Invalid media operation')
            selected=[]
            for path in paths:
                if path.is_dir():
                    selected.extend(p for p in path.rglob('*') if p.is_file() and not p.is_symlink() and media.archivable_workspace_file(p))
                else:selected.append(path)
            if len(selected)>512:raise ValueError('Too many completed media objects')
            # Engine JSON may contain already-persisted output references.
            # Missing bytes are acceptable ONLY when this exact Owner-relative
            # path has a verified R2 catalogue receipt; never accept a foreign,
            # unregistered or linked path as an archived result.
            catalogue=None
            archived=0
            for path in selected:
                if not media.archivable_workspace_file(path):
                    raise ValueError('Registered media required')
                relative=str(path.relative_to(media._root))
                media._media_path(relative)  # rejects traversal and symlinks
                if not path.is_file():
                    if catalogue is None:catalogue=media._catalogue()
                    receipt=catalogue['files'].get(relative)
                    if not receipt or path.is_symlink():
                        raise ValueError('Registered media required')
                    media._verify_head(receipt['key'],receipt['size'],receipt['sha256'])
                    continue
                media.archive_workspace_media(path)
                archived+=1
            return dict(ok=True,files=archived)
        except Exception as exc:
            import logging,traceback
            frames=traceback.extract_tb(exc.__traceback__)[-3:]
            logging.getLogger("montara.private_media").warning(
                "PRIVATE_MEDIA_FAILURE action=%s category=%s frames=%s",action,
                type(exc).__name__,','.join(Path(f.filename).name+':'+str(f.lineno) for f in frames))
            # Cloud SDK errors may contain signed request details. Normalize
            # here so a failed cloud operation cannot terminate the broker or
            # disclose credentials through its bounded control reply.
            raise RuntimeError('Private cloud media unavailable') from None
        finally:proof.close()

    def owner_media(self,owner_id,project_id,*,validate_catalogue=True):
        factory=getattr(self,'private_media_factory',None)
        if factory is None:return None
        from urano.worker_state_policy import require_writable_owner_state
        root=require_writable_owner_state(owner_id,instance=self.ledger.instance)
        # No root or object key may be supplied by the browser. Owner and
        # workspace were independently verified by existing admission.
        if not root.exists():return None
        storage=factory()
        if validate_catalogue:return storage.bind_workspace(root,project_id)
        # hydrate_workspace validates the entire catalogue under its existing
        # lock before any R2 read. Do not perform the same full scan twice.
        return storage.bind_workspace(root,project_id,validate_catalogue=False)

    def verify_owner_storage_before_start(self,owner_id,project_id):
        # systemd provisions the first Owner's private StateDirectory only
        # when it launches the worker. Existing owners still require the
        # original namespace and verified R2 catalogue before spawning.
        media=self.owner_media(owner_id,project_id)
        if media is not None:return
        if self.ledger.latest_for_owner(owner_id) is not None:
            raise RuntimeError('Previously used private Owner storage unavailable')
        # owner_media already validated the namespace parent and rejected
        # symlinks/read-only mounts. systemd alone creates the 0700 root.
        # demo_start rechecks owner_media after real worker readiness.

    @guarded_owner_start
    @serialized_owner_operation
    def demo_start(self, owner_id=OWNER, project_id=PROJECT):
        if getattr(self,'private_media_factory',None) is not None:
            if self.ledger.unverified_for_owner(owner_id):raise BusyOwner('Owner has unfinished work')
            self.verify_owner_storage_before_start(owner_id,project_id)
            # Admission verifies the Owner catalogue, not the last video. Music
            # and Stage share this worker; recover inputs for the authenticated
            # operation in media_owner, after its context is actually known.
        lease=self.ledger.start_trusted(owner_id,project_id)
        unit=self.ledger.reserve_target_unit(lease)
        try:
            props=fixed_launch_properties(unit,self.bundle,jm_bundle=self.jm_bundle,
                                          resources=self.resources,
                                          owner_id=owner_id if self.jm_bundle is not None else None)
            if getattr(self,'private_media_factory',None) is not None:
                props=(*props,'Environment=MONTARA_JM_DEFER_VIDEO_RECOVERY=1')
            if self.ledger.instance.name == 'jmlab':
                # Pin the already installed, root-owned read-only model. A
                # private worker must never try to download another copy.
                props=(*props,
                       'Environment=MONTARA_WHISPER_SMALL_DIR=/opt/montara/models/jmlab-whisper-small-536b0662742c',
                       'Environment=HF_HUB_OFFLINE=1',
                       'Environment=HF_HUB_DISABLE_TELEMETRY=1')
            command=["/usr/bin/systemd-run","--system","--no-block","--collect",
                "--quiet","--unit="+unit]
            for prop in props:
                command.extend(["-p",prop])
            command.extend([
                "/usr/bin/env","/opt/montara-engine/python/bin/python3.11",
                "-u",self.worker_script,
                "/opt/montara-engine",unit,
                *([project_id,str(lease.generation)] if project_id!=PROJECT else []),
                *(["--jm-bundle","/opt/montara-jm",
                    "--private-proxy-limit-mib",str(self.private_preview_limit_mib)]
                  if self.jm_bundle is not None else []),
            ])
            cmd(command,timeout=14)
            ready_path=Path("/run")/unit/READY_FILE
            deadline=time.monotonic()+30
            while time.monotonic()<deadline:
                details=self.control.systemd.show(unit)
                if details.get("ControlGroup")==expected_cgroup(unit) and (
                    details.get("ActiveState")=="active" and
                    details.get("MemoryMax")==str(self.resources.memory_mb*1048576) and
                    details.get("TasksMax")==str(self.resources.tasks_max)):
                    try:
                        marker=json.loads(ready_path.read_text())
                    except (FileNotFoundError,json.JSONDecodeError,PermissionError):
                        marker=None
                    if (marker and marker.get("ready") is True and
                        marker.get("folder")==(
                            "I26-Synthetic" if project_id==PROJECT else project_id)):
                        uid=marker.get("uid")
                        if isinstance(uid,int) and uid not in (0,os.getuid()):
                            if getattr(self,'private_media_factory',None) is not None:
                                if self.owner_media(owner_id,project_id) is None:
                                    raise RuntimeError("Private Owner storage unavailable")
                            self.ledger.mark_running(lease)
                            return {"ok":True,"job_id":lease.job_id,
                                    "generation":lease.generation,"engine_opened":True,
                                    "worker_uid":uid}
                if details.get("ActiveState") in ("failed","inactive"):
                    break
                time.sleep(.25)
            raise RuntimeError("Real isolated Engine not ready")
        except Exception:
            # Never release an uncertain service without OS proof.
            try:
                current=self.ledger.get_trusted(lease.job_id)
                if current and self.control.stop_verified(current):
                    self.ledger.confirm_stopped(
                        self.ledger.request_stop(current),verified_cgroup_empty=True)
            except Exception:
                pass
            raise

    def editor_connect_owner(self, owner_id, project_id, generation):
        """Grant one pinned JM HTTP connection, never proxy media via root."""
        return open_verified_editor_socket(
            self.ledger, self.control.systemd.show,
            owner_id=owner_id, project_id=project_id, generation=generation,
        )

    def ensure_owner_progress(self, owner_id, project_id, submit):
        """Poll the existing media executor instead of timing out cold recovery.

        One real Future per authenticated Owner/workspace; no new worker/job
        is admitted on retries. Errors remain errors, not synthetic readiness.
        """
        completed=None
        with _OWNER_LOCK_GUARD:
            if not hasattr(self,'_owner_start_futures'):self._owner_start_futures={}
            pending=self._owner_start_futures.get(owner_id)
            if pending is not None:
                workspace,future=pending
                if workspace!=project_id:raise BusyOwner('Owner has another recovery in progress')
                if future.done():
                    del self._owner_start_futures[owner_id]
                    completed=future.result()
                else:return {'ok':True,'project_id':project_id,'state':'preparing'}
            if completed is None and not self.ledger.unverified_for_owner(owner_id):
                future=submit(self.ensure_owner,owner_id,project_id)
                self._owner_start_futures[owner_id]=(project_id,future)
                return {'ok':True,'project_id':project_id,'state':'preparing'}
        if completed is not None:
            jobs=self.ledger.unverified_for_owner(owner_id)
            if (len(jobs)!=1 or jobs[0].project_id!=project_id or jobs[0].state!='running'
                    or jobs[0].generation!=completed.get('generation')):
                raise StaleJob('Recovery completed for a superseded generation')
        # Completed Futures are not readiness proof: reverify the actual unit,
        # generation, cgroup and private marker on every successful poll.
        return self.ensure_owner(owner_id,project_id)

    def ensure_owner(self, owner_id, project_id):
        """Idempotent admission for first valid proxy upload and later edits.

        Repeat calls only reuse a verified active worker for the SAME project.
        Never replace or release an uncertain owner unit/cgroup.
        """
        jobs=self.ledger.unverified_for_owner(owner_id)
        if not jobs:
            result=self.demo_start(owner_id,project_id)
            return {"ok":True,"project_id":project_id,
                    "state":"ready","generation":result["generation"]}
        if len(jobs)!=1 or jobs[0].project_id!=project_id or jobs[0].state!="running":
            raise BusyOwner("Owner Engine worker not safely reusable")
        lease=jobs[0]
        unit=self.ledger.target_for_trusted(lease)
        if unit is None:
            raise StaleJob("No pinned Engine worker")
        details=self.control.systemd.show(unit)
        try:
            pid=int(details.get("MainPID","0"))
        except (ValueError,TypeError):
            pid=0
        if (details.get("ActiveState")!="active"
            or details.get("ControlGroup")!=expected_cgroup(unit)
            or pid<=1):
            raise UnverifiedTarget("Owner worker is no longer verified")
        marker=Path("/run")/unit/READY_FILE
        try:
            data=json.loads(marker.read_text())
        except (OSError,ValueError) as exc:
            raise UnverifiedTarget("Owner worker readiness unavailable") from exc
        if (data.get("ready") is not True or data.get("folder")!=project_id
            or type(data.get("uid")) is not int or data["uid"]<=0):
            raise UnverifiedTarget("Owner worker project mismatch")
        return {"ok":True,"project_id":project_id,
                "state":"ready","generation":lease.generation}

    def stage_snapshot_owner(self, owner_id, project_id, generation, owner_db_root):
        """Broker-owned trusted read: no browser-supplied worker endpoint."""
        snapshot = trusted_stage_snapshot(
            owner_id, project_id, generation=generation,
            catalog=ReadOnlyOwnerCatalog(owner_db_root),
            ledger=self.ledger,
            engine_sha=self.bundle.name.removeprefix("engine-"),
            transport=SystemdUnixStageTransport(self.control.systemd.show),
        )
        return {"ok": True, **snapshot}

    def owner_engine_status(self, owner_id):
        """Read-only, broker-authoritative owner slot; never starts or stops.

        Only expose the Owner project's UUID, never internal unit/PID/job ID.
        A running ledger row is NOT enough to claim that the worker is online.
        """
        jobs = self.ledger.unverified_for_owner(owner_id)
        if not jobs:
            return {"ok":True,"state":"off","active_project_id":None}
        if len(jobs) != 1:
            return {"ok":True,"state":"unknown","active_project_id":None}
        lease = jobs[0]
        with _OWNER_LOCK_GUARD:
            closing=getattr(self,'_owner_stop_futures',{}).get(owner_id)
        if closing is not None and closing[:2]==(lease.project_id,lease.generation):
            return {"ok":True,"state":"unknown","active_project_id":lease.project_id,
                    "generation":lease.generation,"closing":True}
        if lease.state != "running":
            return {"ok":True,"state":"unknown",
                    "active_project_id":lease.project_id}
        try:
            unit = self.ledger.target_for_trusted(lease)
            if unit is None:
                raise UnverifiedTarget("Target unit not registered")
            info = self.control.systemd.show(unit)
            pid = int(info.get("MainPID","0"))
            if (info.get("ActiveState")!="active" or
                    info.get("ControlGroup")!=expected_cgroup(unit) or pid<=1):
                raise UnverifiedTarget("Worker not independently active")
            marker=json.loads((Path("/run")/unit/READY_FILE).read_text())
            if (marker.get("ready") is not True or
                    marker.get("folder")!=lease.project_id or
                    type(marker.get("uid")) is not int or marker["uid"]<=0):
                raise UnverifiedTarget("Worker identity not verified")
        except (ValueError,TypeError,OSError,UnverifiedTarget,StaleJob,
                subprocess.SubprocessError):
            return {"ok":True,"state":"unknown",
                    "active_project_id":lease.project_id}
        return {"ok":True,"state":"on","active_project_id":lease.project_id}

    def stop_owner_progress(self, owner_id, project_id, generation, submit):
        """Fence both submission and polling to the exact Owner generation."""
        with _OWNER_LOCK_GUARD:
            latest=self.ledger.latest_for_owner(owner_id)
            if latest is None or (latest.project_id,latest.generation)!=(project_id,generation):
                raise StaleJob('Closure generation no longer current')
            if not hasattr(self,'_owner_stop_futures'):self._owner_stop_futures={}
            pending=self._owner_stop_futures.get(owner_id)
            if pending is not None:
                workspace,previous,future=pending
                if (workspace,previous)!=(project_id,generation):
                    if not future.done():raise BusyOwner('Owner has another closure in progress')
                    del self._owner_stop_futures[owner_id]
                elif not future.done():
                    return {'ok':True,'project_id':project_id,'state':'closing'}
                else:
                    del self._owner_stop_futures[owner_id]
                    result=future.result()
                    latest=self.ledger.latest_for_owner(owner_id)
                    if latest is None or (latest.project_id,latest.generation,latest.state)!=(project_id,generation,'stopped'):
                        raise StaleJob('Closure did not release the original Owner slot')
                    return result
            if latest.state=='stopped':
                return {'ok':True,'project_id':project_id,'state':'stopped'}
            future=submit(self.stop_owner,owner_id,project_id,generation)
            self._owner_stop_futures[owner_id]=(project_id,generation,future)
            return {'ok':True,'project_id':project_id,'state':'closing'}

    @serialized_owner_operation
    def stop_owner(self, owner_id, project_id, generation=None):
        jobs=self.ledger.unverified_for_owner(owner_id)
        if len(jobs)!=1 or jobs[0].project_id!=project_id:
            raise StaleJob("No matching project session")
        current=jobs[0]
        if generation is not None and current.generation!=generation:
            raise StaleJob("Closure generation no longer current")
        if current.state in ("starting","running","orphaned"):
            current=self.ledger.request_stop(current)
        elif current.state!="stopping":
            raise StaleJob("Job already stopped")
        if not self.control.stop_verified(current):
            raise UnverifiedTarget("Cgroup not empty")
        media=self.owner_media(owner_id,project_id)
        if media is not None:
            # The existing barrier has independently proved the exact cgroup
            # empty, and the stopping ledger prevents a new Owner launch.
            # Network IO remains in the host broker; no bucket credential is
            # passed to a PrivateNetwork worker. Failure retains stopping state.
            try:media.checkpoint_workspace(idle=lambda:True)
            except Exception:raise RuntimeError('Cloud archive failed; Owner remains stopping') from None
        self.ledger.confirm_stopped(current,verified_cgroup_empty=True)
        return {"ok":True,"state":"stopped","project_id":project_id}

    def stop(self,payload):
        job_id,generation=parse_stop(payload)
        current=self.ledger.get_trusted(job_id)
        if current is None or current.generation!=generation:
            raise StaleJob("Unknown or stale job")
        if current.state in ("starting","running","orphaned"):
            current=self.ledger.request_stop(current)
        elif current.state!="stopping":
            raise StaleJob("Job already stopped")
        if not self.control.stop_verified(current):
            raise UnverifiedTarget("Cgroup not empty")
        self.ledger.confirm_stopped(current,verified_cgroup_empty=True)
        return {"ok":True,"state":"stopped"}


def dispatch(conn: socket.socket, trusted_uid: int, web_uid: int,
             broker: DemoBroker):
    """Single local request; the peer must be authorized BEFORE parsing."""
    authenticate_peer(conn,trusted_uid=trusted_uid,web_uid=web_uid)
    data=conn.recv(513)
    if len(data)>512 or not data:
        raise ValueError("Invalid broker frame")
    obj=json.loads(data)
    if not isinstance(obj,dict) or not isinstance(obj.get("op"),str):
        raise ValueError("Invalid request")
    if obj["op"]=="ping" and set(obj)=={"op"}:
        return {"ok":True,"service":"montara-i26","mode":"lab"}
    if obj["op"]=="demo_start" and set(obj)=={"op"}:
        return broker.demo_start()
    if obj["op"]=="stop":
        parse_stop(data)
        return broker.stop(data)
    raise ValueError("Operation not allowed")


def dispatch_owner(conn, web_uid:int, owner_db_root:Path, broker:DemoBroker, *, h4_gid=None, media_submit=None):
    """Independent session, CSRF and project verification in the root broker."""
    import struct
    raw=conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,struct.calcsize("3i"))
    pid,uid,gid=struct.unpack("3i",raw)
    if pid<=0 or uid!=web_uid:
        raise PermissionError("Unauthorized browser service account")
    data=conn.recv(16385)
    while data and len(data)<=16384:
        try:json.loads(data);break
        except (ValueError,UnicodeError):
            more=conn.recv(16385-len(data))
            if not more:break
            data+=more
    if not data or len(data)>16384:
        raise ValueError("Owner frame denied")
    # The read path has a separate strict schema including the worker
    # generation. It rechecks the existing broker-side Google session+CSRF.
    # Dispatch on the parsed operation, not a substring inside raw JSON.
    # An encoded string or unrelated field cannot select a privileged route.
    try:
        envelope=json.loads(data)
    except (ValueError,UnicodeError) as exc:
        raise ValueError("Invalid private owner frame") from exc
    if not isinstance(envelope,dict):
        raise ValueError("Invalid private owner frame")
    if envelope == PROBE and h4_gid is not None:
        return {"ok": True, "owner_identity": broker_identity(owner_db_root, web_uid, h4_gid)}
    if envelope.get('op')=='media_owner':
        from urano.private_editor_connect_admission import verify_owner_media_request
        owner,workspace,generation,action,references=verify_owner_media_request(data,owner_db_root=owner_db_root)
        if media_submit is not None:return media_submit(broker.media_owner,owner,workspace,generation,action,references)
        return broker.media_owner(owner,workspace,generation,action,references)
    if len(data)>384:raise ValueError('Owner frame denied')
    if envelope.get("op")=="connect_editor":
        owner_id,project_id,generation=verify_editor_connect_request(
            data,owner_db_root=owner_db_root)
        return broker.editor_connect_owner(owner_id,project_id,generation)
    if envelope.get("op")=="close_owner_generation":
        proof=dict(envelope);proof["op"]="connect_editor"
        owner_id,project_id,generation=verify_editor_connect_request(
            json.dumps(proof,separators=(",",":")).encode(),owner_db_root=owner_db_root)
        if media_submit is not None and getattr(broker,'private_media_factory',None) is not None:
            return broker.stop_owner_progress(owner_id,project_id,generation,media_submit)
        return broker.stop_owner(owner_id,project_id,generation)
    if envelope.get("op")=="stage_snapshot_owner":
        owner_id,project_id,generation=verify_stage_owner_request(
            data,owner_db_root=owner_db_root)
        return broker.stage_snapshot_owner(
            owner_id,project_id,generation,owner_db_root)
    op,owner_id,project_id=verify_owner_and_project(data,owner_db_root=owner_db_root)
    if op=="status_owner":
        return broker.owner_engine_status(owner_id)
    if media_submit is not None and getattr(broker,'private_media_factory',None) is not None:
        # Start/reopen/close can hydrate or checkpoint R2 too. Never run
        # these potentially long transfers on the reserved control executor.
        if op=="ensure_owner":return broker.ensure_owner_progress(owner_id,project_id,media_submit)
        if op=="close_owner":return media_submit(broker.stop_owner,owner_id,project_id)
        if op=="open_owner":
            def opened():
                result=broker.demo_start(owner_id,project_id)
                return {"ok":True,"project_id":project_id,"state":"ready","generation":result["generation"]}
            return media_submit(opened)
    if op=="ensure_owner":
        return broker.ensure_owner(owner_id,project_id)
    if op=="open_owner":
        result=broker.demo_start(owner_id,project_id)
        # Do not disclose systemd/worker/unit identifiers to HTTP.
        return {"ok":True,"project_id":project_id,"state":"ready",
                "generation":result["generation"]}
    if op=="close_owner":
        return broker.stop_owner(owner_id,project_id)
    raise ValueError("Invalid owner operation")


def serve_broker_connections(listeners,handler,*,stop_event=None,metrics=None,defer_media=False):
    """Bounded existing listener: media cannot occupy the control executors."""
    counts=metrics if metrics is not None else {}
    counts.update(admitted=0,rejected=0,inflight=0,peak=0,media_peak=0,media_inflight=0,media_rejected=0)
    capacity=threading.BoundedSemaphore(8);media_capacity=threading.BoundedSemaphore(4);guard=threading.Lock()
    with ThreadPoolExecutor(max_workers=4,thread_name_prefix='montara-control')as executor, ThreadPoolExecutor(max_workers=2,thread_name_prefix='montara-media')as media:
        def submit_media(fn,*args):
            if not media_capacity.acquire(blocking=False):
                with guard:counts['media_rejected']+=1
                raise BusyOwner('Media admission full')
            with guard:
                counts['media_inflight']+=1
                counts['media_peak']=max(counts['media_peak'],counts['media_inflight'])
            def work():
                try:return fn(*args)
                finally:
                    with guard:counts['media_inflight']-=1
                    media_capacity.release()
            return media.submit(work)
        def release(_=None):
            with guard:counts['inflight']-=1
            capacity.release()
        def run(conn,listener):
            deferred=False
            try:
                result=handler(conn,listener,submit_media)if defer_media else handler(conn,listener)
                if isinstance(result,Future):
                    deferred=True;result.add_done_callback(release)
            finally:
                if not deferred:release()
        while stop_event is None or not stop_event.is_set():
            ready,_,_=select.select(listeners,[],[],.2)
            for listener in ready:
                conn,_=listener.accept()
                if not capacity.acquire(blocking=False):
                    with guard:counts['rejected']+=1
                    conn.close();continue
                with guard:
                    counts['admitted']+=1;counts['inflight']+=1
                    counts['peak']=max(counts['peak'],counts['inflight'])
                executor.submit(run,conn,listener)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--bundle",required=True)
    parser.add_argument("--trusted-uid",required=True,type=int)
    parser.add_argument("--web-uid",required=True,type=int)
    parser.add_argument("--web-gid",type=int)
    parser.add_argument("--owner-db-root")
    parser.add_argument("--r2-private-config")
    parser.add_argument("--jm-bundle")
    parser.add_argument("--worker-memory-mb",type=int,default=768)
    parser.add_argument("--worker-cpu-percent",type=int,default=100)
    parser.add_argument("--worker-tasks-max",type=int,default=64)
    parser.add_argument("--private-proxy-limit-mib",type=int,default=256)
    parser.add_argument("--worker-script")
    parser.add_argument("--h4-native-isolated",action="store_true")
    parser.add_argument("--h4-instance", default="")
    args=parser.parse_args()
    instance=H4Instance(args.h4_instance)
    # H4 has fixed, distinct sockets and ledger. Never infer IPC paths from
    # HTTP, and never let a new isolated broker unlink a live beta socket.
    broker_socket,owner_socket,ledger_path=operator_broker_namespace(
        isolated_h4=args.h4_native_isolated,
        owner_db_root=args.owner_db_root,
        worker_script=args.worker_script,
        jm_bundle=args.jm_bundle, instance=instance)
    if os.geteuid()!=0:
        raise RuntimeError("Only root-owned service may manage the isolated systemd units")
    if args.trusted_uid<=0 or args.trusted_uid==args.web_uid:
        raise ValueError("Broker caller must not be web UID or root")
    if not re.fullmatch(r"/opt/montara/bundles/engine-[0-9a-f]{40}",args.bundle):
        raise ValueError("Invalid pinned bundle")
    bundle=Path(args.bundle)
    if (bundle.is_symlink() or bundle.stat().st_uid != 0 or
        bundle.stat().st_mode & 0o022 or
        not (bundle / "engine" / "server" / "api.py").is_file()):
        raise ValueError("Engine bundle must be root-owned and immutable")
    if args.jm_bundle:
        if not re.fullmatch(r"/opt/montara/bundles/jm-[0-9a-f]{40}",args.jm_bundle):
            raise ValueError("Unpinned private JM editor bundle")
        jm=Path(args.jm_bundle)
        if (jm.is_symlink() or jm.stat().st_uid!=0 or jm.stat().st_mode & 0o022
                or not (jm/"app.py").is_file()
                or not (jm/"web/index.html").is_file()
                or not (jm/"web/montara.js").is_file()
                or not (jm/"web/companion.js").is_file()):
            raise ValueError("Private JM bundle must be root-owned and complete")
        from urano.jm_bundle_manifest import (
            verify_jm_bundle_files, verify_pinned_chema_manifest
        )
        manifest_file=jm/"montara-jm-bundle.json"
        if (manifest_file.is_symlink() or not manifest_file.is_file()
                or manifest_file.stat().st_size > 8192
                or manifest_file.stat().st_uid != 0
                or manifest_file.stat().st_mode & 0o022):
            raise ValueError("Untrusted original JM release manifest")
        try:
            manifest=json.loads(manifest_file.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError) as exc:
            raise ValueError("Corrupt original JM release manifest") from exc
        verify_pinned_chema_manifest(
            manifest,expected_editor_commit=jm.name[3:],
            expected_engine_commit=bundle.name[7:],
            expected_private_preview_limit_mib=args.private_proxy_limit_mib)
        verify_jm_bundle_files(jm,manifest)
    if args.h4_native_isolated:
        broker_identity(instance.mount, args.web_uid, args.web_gid)
    resources=WorkerResourceProfile(args.worker_memory_mb,args.worker_cpu_percent,
                                    args.worker_tasks_max)
    media_factory=None
    if args.r2_private_config:
        from urano.r2_private_s3 import broker_private_r2_factory
        media_factory=broker_private_r2_factory(args.r2_private_config,instance=instance)
    broker=DemoBroker(args.bundle,jm_bundle=args.jm_bundle,resources=resources,
                      private_preview_limit_mib=args.private_proxy_limit_mib,
                      worker_script=args.worker_script,
                      ledger_path=ledger_path, instance=instance,private_media_factory=media_factory)
    if broker_socket.is_symlink():
        raise RuntimeError("Socket symlink forbidden")
    if broker_socket.exists():
        broker_socket.unlink()
    srv=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    owner_srv=None
    try:
        srv.bind(str(broker_socket))
        os.chmod(broker_socket,0o660)
        srv.listen(8)
        if args.owner_db_root:
            if (args.web_gid is None or args.web_uid<=0 or args.web_gid<=0
                or Path(args.owner_db_root).is_symlink()):
                raise ValueError("Invalid owner identity or readonly DB mount")
            if owner_socket.parent.is_symlink():
                raise RuntimeError("Owner socket path linked")
            owner_socket.parent.mkdir(mode=0o710,parents=True,exist_ok=True)
            os.chown(owner_socket.parent,0,args.web_gid)
            os.chmod(owner_socket.parent,0o710)
            if owner_socket.is_symlink():
                raise RuntimeError("Owner socket symlink forbidden")
            owner_socket.unlink(missing_ok=True)
            owner_srv=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            owner_srv.bind(str(owner_socket))
            os.chown(owner_socket,0,args.web_gid)
            os.chmod(owner_socket,0o660)
            owner_srv.listen(8)
        listeners=[srv]+([owner_srv] if owner_srv is not None else [])
        # Bounded concurrency on the existing listener. A slow R2 operation
        # cannot occupy the sole control thread for unrelated Owners.
        def handle_connection(conn,listener,media_submit):
            def reply(result):
                with conn:
                    try:
                        if isinstance(result,EditorFdLease):send_editor_fd(conn,result)
                        else:conn.sendall(json.dumps(result,separators=(",",":")).encode()+b"\n")
                    except OSError:pass
            conn.settimeout(6)
            try:
                result=dispatch(conn,args.trusted_uid,args.web_uid,broker)if listener is srv else dispatch_owner(conn,args.web_uid,Path(args.owner_db_root),broker,h4_gid=args.web_gid if args.h4_native_isolated else None,media_submit=media_submit)
            except Exception as exc:result={"ok":False,"error":type(exc).__name__}
            if isinstance(result,Future):
                def completed(f):
                    try:r=f.result()
                    except Exception as exc:r={"ok":False,"error":type(exc).__name__}
                    reply(r)
                result.add_done_callback(completed);return result
            reply(result)
        serve_broker_connections(listeners,handle_connection,defer_media=True)

    finally:
        srv.close()
        if owner_srv is not None:
            owner_srv.close()
            owner_socket.unlink(missing_ok=True)
        broker_socket.unlink(missing_ok=True)


if __name__=="__main__":
    main()

