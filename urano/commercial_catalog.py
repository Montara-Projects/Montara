"""Commercial product catalogue, C1 policy only.

Not an entitlement store, quota reservation ledger or production authorization.
Only use evaluation helpers with server-verified account and usage state.
Provisional upload/render limits require real workload benchmarks.
"""
from dataclasses import dataclass
from types import MappingProxyType

GB = 1_000_000_000
MB = 1_000_000
VERSION = "2026-12-28-c1"
BASIC = frozenset({"push", "stage", "mixer_basic", "music_recognition", "loops",
                   "frame_preview", "photo_auto_motion", "cloud_render"})
CREATE = BASIC | {"mixer_full", "companion", "swap", "manual_zoom", "captions", "whisper"}
PLUS = CREATE | {"camera_motion_edit", "keyframes", "stabilization", "camera_360",
                 "auto_lighting", "advanced_captions"}
STUDIO = PLUS | {"advanced_image", "batch_processing", "export_4k"}


@dataclass(frozen=True)
class Plan:
    id: str
    name: str
    cents: int
    storage_bytes: int
    push_limit: int | None
    stage_limit: int
    max_reel_seconds: int
    max_stage_seconds: int
    max_output_short_edge: int
    cloud_file_bytes: int
    cloud_project_bytes: int
    members: int
    features: frozenset[str]
    lifetime_trial: bool = False
    invite_only: bool = False

    def public(self):
        if self.invite_only:
            raise ValueError("Private plan cannot be published")
        return dict(id=self.id, name=self.name, cents=self.cents,
                    currency="eur", interval=None if self.lifetime_trial else "month",
                    storage_bytes=self.storage_bytes, push_limit=self.push_limit,
                    stage_limit=self.stage_limit, max_reel_seconds=self.max_reel_seconds,
                    max_stage_seconds=self.max_stage_seconds,
                    max_output_short_edge=self.max_output_short_edge,
                    cloud_file_bytes=self.cloud_file_bytes,
                    cloud_project_bytes=self.cloud_project_bytes, members=self.members,
                    features=sorted(self.features), lifetime_trial=self.lifetime_trial,
                    watermark=self.lifetime_trial,
                    remote_budget_certified=False,
                    unlimited_push_fair_use=self.push_limit is None)


PLANS = MappingProxyType({
    "free": Plan("free", "Free", 0, 2*GB, 2, 1, 30, 120, 400, 250*MB, GB, 1, BASIC,
                 lifetime_trial=True),
    "starter": Plan("starter", "Starter", 1499, 50*GB, 4, 1, 60, 600, 1080, GB, 5*GB, 2, CREATE),
    "plus": Plan("plus", "Plus", 2999, 130*GB, 10, 4, 60, 1200, 1080, 5*GB, 30*GB, 5, PLUS),
    "pro": Plan("pro", "Premium", 4990, 200*GB, None, 30, 60, 1800, 2160, 25*GB, 100*GB, 10, STUDIO),
    "developer": Plan("developer", "Developer", 0, 50*GB, None, 30, 60, 1800, 2160,
                      25*GB, 100*GB, 10, STUDIO | {"experimental"}, invite_only=True),
})
PAID = MappingProxyType({p.id: (p.name, p.cents) for p in PLANS.values()
                         if p.cents and not p.invite_only})


def allows_feature(plan_id: str, feature: str) -> bool:
    return plan_id in PLANS and feature in PLANS[plan_id].features


def within_production_quota(plan_id: str, kind: str, *, push_used: int, stage_used: int) -> bool:
    """Counts include active reservations. Free counts are lifetime, paid per billing cycle.
    This is only a catalogue predicate; Studio cloud budget is independently required.
    """
    if (plan_id not in PLANS or kind not in ("push", "stage")
        or type(push_used) is not int or type(stage_used) is not int
        or min(push_used, stage_used) < 0):
        return False
    plan = PLANS[plan_id]
    if plan.lifetime_trial:
        return (stage_used == 0 and push_used < 2) if kind == "push" else (push_used == 0 and stage_used == 0)
    if kind == "push":
        return plan.push_limit is None or push_used < plan.push_limit
    return stage_used < plan.stage_limit


def within_cloud_upload(plan_id: str, *, file_bytes: int, project_bytes: int, account_bytes: int) -> bool:
    """Existing occupied/reserved bytes exclude the proposed new file; atomic reservation still required."""
    if plan_id not in PLANS or any(type(n) is not int or n < 0 for n in
                                   (file_bytes, project_bytes, account_bytes)):
        return False
    p = PLANS[plan_id]
    return (0 < file_bytes <= p.cloud_file_bytes
            and project_bytes <= account_bytes
            and project_bytes + file_bytes <= p.cloud_project_bytes
            and account_bytes + file_bytes <= p.storage_bytes)
