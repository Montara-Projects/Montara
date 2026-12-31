"""Local product HTTP boundary over the single Core product store.
No arbitrary paths, worker calls, plan assignments, or source uploads here.
"""
from dataclasses import asdict
from hmac import compare_digest
from flask import Blueprint, jsonify, request, send_file
from montara_core.api.authenticated import SESSION
from montara_core.application.identity import AuthError
from montara_core.application.ports import StorageError
from montara_core.domain.jobs import JobNotFound, TransitionError
from montara_core.domain.projects import InvalidValue, ProjectNotFound


def product_blueprint(auth,store):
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
    @bp.errorhandler(StorageError)
    def storage(_):return jsonify(error="storage_unavailable"),503

    @bp.post("/projects/<project>/jobs")
    def submit(project):
        actor,body=session(mutation=True)
        if set(body)!={"key","kind","recipe"}:raise InvalidValue("invalid job fields")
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

    @bp.get("/jobs/<job>/download")
    def download(job):
        actor=session()
        path=store.product_artifact(actor.account,job)
        return send_file(path,as_attachment=True,download_name=path.name,conditional=True)

    return bp
