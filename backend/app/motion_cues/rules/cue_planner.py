from __future__ import annotations

from dataclasses import dataclass

from .primitives import MotionPrimitive


@dataclass(frozen=True)
class CuePlan:
    primary: tuple[MotionPrimitive, ...]
    body: MotionPrimitive | None
    arms: MotionPrimitive | None
    legs: MotionPrimitive | None
    footwork: MotionPrimitive | None

    def has_body_action(self, *names: str) -> bool:
        return self.body is not None and self.body.name in names


def plan_motion_cues(primitives: list[MotionPrimitive]) -> CuePlan:
    by_scope = {
        "body": _best_for_scope(primitives, "body"),
        "arms": _best_for_scope(primitives, "arms"),
        "legs": _best_for_scope(primitives, "legs"),
        "footwork": _best_for_scope(primitives, "footwork"),
    }
    by_scope = _suppress_redundant_support(by_scope)
    primary = _select_primary(by_scope)

    return CuePlan(
        primary=tuple(primary),
        body=by_scope["body"],
        arms=by_scope["arms"],
        legs=by_scope["legs"],
        footwork=by_scope["footwork"],
    )


def _best_for_scope(primitives: list[MotionPrimitive], scope: str) -> MotionPrimitive | None:
    scoped = [primitive for primitive in primitives if primitive.scope == scope]
    if not scoped:
        return None
    scoped.sort(key=_weighted_score, reverse=True)
    best = scoped[0]
    if best.score < 0.28:
        return None
    return best


def _select_primary(by_scope: dict[str, MotionPrimitive | None]) -> list[MotionPrimitive]:
    candidates = [primitive for primitive in by_scope.values() if primitive is not None]
    if not candidates:
        return []

    candidates.sort(key=_weighted_score, reverse=True)
    primary = candidates[:2]

    body = by_scope.get("body")
    if body is not None and body not in primary and body.score >= 0.45:
        primary = [body, primary[0]]

    return primary[:2]


def _suppress_redundant_support(by_scope: dict[str, MotionPrimitive | None]) -> dict[str, MotionPrimitive | None]:
    body = by_scope.get("body")
    legs = by_scope.get("legs")
    footwork = by_scope.get("footwork")

    if body and legs:
        if body.name in {"squat", "sink"} and legs.name in {"bend", "bend_low"}:
            by_scope["legs"] = None
        elif body.name in {"rise", "lift"} and legs.name in {"extend", "extend_rise"}:
            by_scope["legs"] = None

    if body and footwork:
        if body.name == "travel" and footwork.name == "side_step" and body.direction == footwork.direction:
            by_scope["footwork"] = footwork

    return by_scope


def _weighted_score(primitive: MotionPrimitive) -> float:
    weights = {
        "body": 1.2,
        "footwork": 1.08,
        "arms": 1.0,
        "legs": 0.92,
    }
    name_bonus = {
        "squat": 0.15,
        "rise": 0.12,
        "turn_to_side": 0.14,
        "turn_to_front": 0.12,
        "twist": 0.08,
        "arc_up_open": 0.08,
        "arc_down_close": 0.08,
        "side_step": 0.08,
    }
    return primitive.score * weights.get(primitive.scope, 1.0) + name_bonus.get(primitive.name, 0.0)

