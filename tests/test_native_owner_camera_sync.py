from urano.native_owner_stage_http import native_stage_route


def test_camera_anchor_has_only_the_reviewed_mutating_route():
    path = "/api/v1/stages/sync/anchor"
    assert native_stage_route("POST", path).kind == "json"
    assert native_stage_route("GET", path) is None
    assert native_stage_route("POST", path, "project_id=/other/project") is None
