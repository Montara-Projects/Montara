from urano.native_owner_stage_http import native_stage_route


def test_camera_anchor_has_only_the_reviewed_mutating_route():
    path = "/api/v1/stages/sync/anchor"
    assert native_stage_route("POST", path).kind == "json"
    assert native_stage_route("GET", path) is None
    assert native_stage_route("POST", path, "project_id=/other/project") is None


def test_camera_frame_comparison_has_only_a_scoped_post():
    path = "/api/v1/stages/sync/compare"
    assert native_stage_route("POST", path).kind == "json"
    assert native_stage_route("GET", path) is None
    assert native_stage_route("POST", path, "clip_id=other") is None
