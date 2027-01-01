"""Local product HTTP boundary over the single Core product store.
No arbitrary paths, worker calls, plan assignments, or source uploads here.
"""
from dataclasses import asdict
from hmac import compare_digest
from pathlib import Path
import tempfile
import subprocess
from flask import Blueprint, jsonify, request, send_file
from montara_core.api.authenticated import SESSION
from montara_core.application.identity import AuthError
from montara_core.application.ports import StorageError
from montara_core.domain.jobs import JobNotFound, TransitionError
from montara_core.domain.projects import InvalidValue, ProjectNotFound


def product_blueprint(auth,store,*,billing=None,origin=None):
    bp=Blueprint("core_product_lab",__name__,url_prefix="/api/product")

    def session(*,mutation=False):
        current=auth.session(request.cookies.get(SESSION))
        if mutation:
            if request.mimetype!="application/json":raise InvalidValue("JSON required")
            body=request.get_json()
            if not isinstance(body,dict):raise InvalidValue("invalid body")
            context=body.pop("session_context",None)
            if not isinstance(context,str) or not context.isascii() or not compare_digest(current.context,context):
                raise AuthError("session changed")
            return current,body
        return current

    def refresh(owner):
        if billing is not None:
            try:billing.reconcile_core(owner,store)
            except Exception as exc:raise StorageError("billing verification unavailable") from exc

    if billing is not None:
        @bp.post("/billing/checkout")
        def checkout():
            actor,body=session(mutation=True)
            if set(body)!={"plan"}:raise InvalidValue("invalid checkout")
            from urano.commercial import Conflict
            try:return jsonify(url=billing.checkout(actor.account,body["plan"],origin))
            except Conflict:return jsonify(error="checkout_conflict"),409
            except ValueError:return jsonify(error="invalid_checkout"),400
            except Exception:return jsonify(error="billing_unavailable"),503

        @bp.post("/billing/portal")
        def portal():
            actor,body=session(mutation=True)
            if body:raise InvalidValue("invalid portal")
            try:return jsonify(url=billing.portal(actor.account,origin))
            except ValueError:return jsonify(error="invalid_portal"),400
            except Exception:return jsonify(error="billing_unavailable"),503

        @bp.post("/billing/webhook")
        def webhook():
            if request.content_length is not None and request.content_length>1024*1024:
                return jsonify(error="event_too_large"),413
            raw=request.stream.read(1024*1024+1)
            if len(raw)>1024*1024:return jsonify(error="event_too_large"),413
            try:
                owner=billing.webhook(raw,request.headers.get("Stripe-Signature",""))
            except ValueError:return jsonify(error="invalid_event"),400
            except Exception:return jsonify(error="billing_unavailable"),503
            # Valid provider events are not acknowledged until Core accepts the
            # entitlement. On failure Stripe can retry; the persisted event ID
            # still returns the linked owner and reconciles current state.
            try:
                if owner:billing.reconcile_core(owner,store)
            except Exception:return jsonify(error="billing_unavailable"),503
            return jsonify(received=True)

    @bp.errorhandler(AuthError)
    def denied(_):return jsonify(error="authentication_required"),401
    @bp.errorhandler(InvalidValue)
    @bp.errorhandler(ValueError)
    def invalid(_):return jsonify(error="invalid_request"),400
    @bp.errorhandler(ProjectNotFound)
    @bp.errorhandler(JobNotFound)
    def missing(_):return jsonify(error="not_found"),404
    @bp.errorhandler(TransitionError)
    def conflict(_):return jsonify(error="product_admission_denied"),409
    from urano.production_storage_guard import InsufficientStorage
    @bp.errorhandler(InsufficientStorage)
    def insufficient_storage(_):return jsonify(error="insufficient_storage"),507
    @bp.errorhandler(StorageError)
    def storage(_):return jsonify(error="storage_unavailable"),503

    @bp.get("/projects/<project>/sources")
    def sources(project):
        actor=session()
        return jsonify(store.list_product_sources(actor.account,project))

    @bp.post("/projects/<project>/sources")
    def upload(project):
        actor=session()
        context=request.headers.get("X-Montara-Session-Context")
        if not isinstance(context,str) or not context.isascii() or not compare_digest(actor.context,context):
            raise AuthError("session changed")
        if request.mimetype!="application/octet-stream":
            raise InvalidValue("binary media required")
        size=request.content_length
        limit=64*1024*1024
        if size is None or not 0<size<=limit:
            return jsonify(error="local_upload_limit",max_bytes=limit),413
        refresh(actor.account)
        store.check_product_upload(actor.account,project,size)
        # Flask 3.1 permits an endpoint-specific limit before the stream is read.
        request.max_content_length=limit
        from urano.modular_product_worker import import_local_source
        with tempfile.TemporaryDirectory(prefix=".incoming-",dir=store.source_root) as directory:
            path=Path(directory)/"upload.bin"
            remaining=size
            with path.open("xb") as output:
                while remaining:
                    block=request.stream.read(min(remaining,1024*1024))
                    if not block:raise InvalidValue("truncated upload")
                    output.write(block);remaining-=len(block)
            try:
                source=import_local_source(store,store.source_root,actor.account,project,path)
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:
                raise InvalidValue("unsupported media") from e
        return jsonify(next(x for x in store.list_product_sources(actor.account,project) if x["id"]==source)),201

    from urano.modular_product_ingress import Ingress, CHUNK
    ingress=Ingress(store)

    @bp.get("/projects/<project>/uploads")
    def active_upload(project):
        actor=session()
        return jsonify(store.active_product_ingress(actor.account,project))

    @bp.post("/projects/<project>/uploads")
    def begin_upload(project):
        actor,body=session(mutation=True)
        if set(body)!={"id","size","commitment"}:raise InvalidValue("invalid upload")
        refresh(actor.account)
        return jsonify(ingress.begin(actor.account,project,body["id"],body["size"],body["commitment"])),201

    @bp.get("/projects/<project>/uploads/<upload>")
    def upload_status(project,upload):
        actor=session()
        return jsonify(ingress.status(actor.account,project,upload))

    @bp.post("/projects/<project>/uploads/<upload>/chunk")
    def upload_chunk(project,upload):
        actor=session()
        if request.headers.get("X-Montara-Session-Context")!=actor.context:raise AuthError("session changed")
        if request.mimetype!="application/octet-stream":raise InvalidValue("binary chunk required")
        size=request.content_length
        if size is None or not 0<size<=CHUNK:return jsonify(error="chunk_too_large"),413
        # Core rechecks the current quota on each chunk. Billing is refreshed
        # at begin/finalize; signed webhooks update Core during the transfer.
        store.product_ingress(actor.account,project,upload,admit=True)
        request.max_content_length=CHUNK
        offset=int(request.headers.get("X-Montara-Upload-Offset","-1"))
        data=request.stream.read(size)
        if len(data)!=size:raise InvalidValue("truncated chunk")
        return jsonify(ingress.append(actor.account,project,upload,offset,data,request.headers.get("X-Montara-Chunk-SHA256")))

    @bp.post("/projects/<project>/uploads/<upload>/complete")
    def complete_upload(project,upload):
        actor,body=session(mutation=True)
        if body:raise InvalidValue("invalid upload completion")
        refresh(actor.account)
        return jsonify(ingress.finish(actor.account,project,upload)),201

    @bp.post("/projects/<project>/uploads/<upload>/abort")
    def abort_upload(project,upload):
        actor,body=session(mutation=True)
        if body:raise InvalidValue("invalid upload cancellation")
        ingress.abort(actor.account,project,upload)
        return jsonify(cancelled=True)

    @bp.post("/jobs/<job>/retry")
    def retry(job):
        actor,body=session(mutation=True)
        if set(body)!={"generation"} or type(body["generation"]) is not int:
            raise InvalidValue("invalid retry")
        refresh(actor.account)
        return jsonify(asdict(store.retry_product(actor.account,job,body["generation"])))

    @bp.post("/projects/<project>/jobs")
    def submit(project):
        actor,body=session(mutation=True)
        if set(body)!={"key","kind","recipe"}:raise InvalidValue("invalid job fields")
        refresh(actor.account)
        job=store.submit_product(actor.account,project,body["key"],body["kind"],body["recipe"])
        return jsonify(asdict(job)),202

    @bp.get("/jobs/<job>")
    def status(job):
        actor=session()
        return jsonify(asdict(store.get(actor.account,job)))

    @bp.post("/jobs/<job>/cancel")
    def cancel(job):
        actor,body=session(mutation=True)
        if set(body)!={"generation"} or type(body["generation"]) is not int:raise InvalidValue("invalid cancel")
        return jsonify(asdict(store.cancel(actor.account,job,body["generation"],None)))

    @bp.get("/jobs/<job>/review")
    def review(job):
        actor=session()
        return jsonify(store.product_review(actor.account,job))

    @bp.get("/jobs/<job>/frames/<int:index>")
    def thumbnail(job,index):
        actor=session()
        return send_file(store.product_thumbnail(actor.account,job,index),mimetype="image/jpeg",conditional=True)

    @bp.get("/jobs/<job>/play")
    def play(job):
        actor=session()
        path=store.product_artifact(actor.account,job)
        mime={".mp4":"video/mp4",".mp3":"audio/mpeg"}.get(path.suffix)
        if mime is None:raise StorageError("unsupported result")
        return send_file(path,mimetype=mime,as_attachment=False,conditional=True)

    @bp.get("/jobs/<job>/download")
    def download(job):
        actor=session()
        path=store.product_artifact(actor.account,job)
        return send_file(path,as_attachment=True,download_name=path.name,conditional=True)

    return bp
