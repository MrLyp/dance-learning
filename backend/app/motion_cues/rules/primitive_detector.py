from __future__ import annotations

from .pose_features import PoseFeatures
from .primitives import MotionPrimitive


def detect_motion_primitives(previous: PoseFeatures, current: PoseFeatures) -> list[MotionPrimitive]:
    primitives: list[MotionPrimitive] = []
    primitives.extend(_body_primitives(previous, current))
    primitives.extend(_arm_primitives(previous, current))
    primitives.extend(_leg_primitives(previous, current))
    primitives.extend(_footwork_primitives(previous, current))
    return primitives


def _body_primitives(previous: PoseFeatures, current: PoseFeatures) -> list[MotionPrimitive]:
    primitives: list[MotionPrimitive] = []
    center_dx = current.center_x - previous.center_x
    center_dy = current.center_y - previous.center_y
    knee_delta = _average_delta(
        previous.left_knee_angle,
        current.left_knee_angle,
        previous.right_knee_angle,
        current.right_knee_angle,
    )

    if center_dy > 0.16 and knee_delta is not None and knee_delta < -12:
        primitives.append(_primitive("body", "squat", _score(center_dy, 0.14, 0.3), evidence={"dy": center_dy}))
    elif center_dy > 0.1:
        primitives.append(_primitive("body", "sink", _score(center_dy, 0.09, 0.24), evidence={"dy": center_dy}))
    elif center_dy < -0.14 and knee_delta is not None and knee_delta > 8:
        primitives.append(_primitive("body", "rise", _score(abs(center_dy), 0.12, 0.28), evidence={"dy": center_dy}))
    elif center_dy < -0.1:
        primitives.append(_primitive("body", "lift", _score(abs(center_dy), 0.09, 0.22), evidence={"dy": center_dy}))

    if abs(center_dx) > 0.12:
        primitives.append(
            _primitive(
                "body",
                "travel",
                _score(abs(center_dx), 0.1, 0.28),
                direction="right" if center_dx > 0 else "left",
                evidence={"dx": center_dx},
            ),
        )

    rotation = _rotation_primitive(previous, current)
    if rotation:
        primitives.append(rotation)

    return primitives


def _rotation_primitive(previous: PoseFeatures, current: PoseFeatures) -> MotionPrimitive | None:
    width_delta = _delta(previous.shoulder_width, current.shoulder_width)
    angle_delta = _angle_delta(previous.shoulder_angle, current.shoulder_angle)
    lean_delta = _delta(previous.torso_lean_x, current.torso_lean_x)
    width_score = _score(abs(width_delta or 0.0), 0.07, 0.18)
    angle_score = _score(abs(angle_delta or 0.0), 7.0, 20.0)
    lean_score = _score(abs(lean_delta or 0.0), 0.06, 0.16)
    score = max(width_score, angle_score, lean_score)
    if score <= 0:
        return None

    direction = None
    if lean_delta is not None and abs(lean_delta) > 0.06:
        direction = "right" if lean_delta > 0 else "left"
    elif angle_delta is not None and abs(angle_delta) > 7:
        direction = "right" if angle_delta > 0 else "left"

    if width_delta is not None and width_delta < -0.07:
        name = "turn_to_side"
    elif width_delta is not None and width_delta > 0.07:
        name = "turn_to_front"
    else:
        name = "twist"

    return _primitive(
        "body",
        name,
        score,
        direction=direction,
        evidence={
            "shoulder_width_delta": width_delta or 0.0,
            "shoulder_angle_delta": angle_delta or 0.0,
            "torso_lean_delta": lean_delta or 0.0,
        },
    )


def _arm_primitives(previous: PoseFeatures, current: PoseFeatures) -> list[MotionPrimitive]:
    left_dx = _delta(previous.left_wrist_x, current.left_wrist_x)
    left_dy = _delta(previous.left_wrist_y, current.left_wrist_y)
    right_dx = _delta(previous.right_wrist_x, current.right_wrist_x)
    right_dy = _delta(previous.right_wrist_y, current.right_wrist_y)
    wrist_width_delta = _wrist_width_delta(previous, current)
    primitives: list[MotionPrimitive] = []

    both_up = _is_up(left_dy) and _is_up(right_dy)
    both_down = _is_down(left_dy) and _is_down(right_dy)
    opening = wrist_width_delta is not None and wrist_width_delta > 0.12
    closing = wrist_width_delta is not None and wrist_width_delta < -0.12

    if both_up and opening:
        primitives.append(_primitive("arms", "arc_up_open", _average_score(left_dy, right_dy, 0.14, 0.32), sides=("both",)))
    elif both_down and closing:
        primitives.append(_primitive("arms", "arc_down_close", _average_score(left_dy, right_dy, 0.14, 0.32), sides=("both",)))
    elif both_up:
        primitives.append(_primitive("arms", "raise", _average_score(left_dy, right_dy, 0.14, 0.32), sides=("both",)))
    elif both_down:
        primitives.append(_primitive("arms", "lower", _average_score(left_dy, right_dy, 0.14, 0.32), sides=("both",)))
    elif opening:
        primitives.append(_primitive("arms", "open", _score(wrist_width_delta or 0.0, 0.11, 0.3), sides=("both",)))
    elif closing:
        primitives.append(_primitive("arms", "close", _score(abs(wrist_width_delta or 0.0), 0.11, 0.3), sides=("both",)))

    if _is_crossed(current):
        primitives.append(_primitive("arms", "cross", 0.86, sides=("both",)))
    elif _has_high_low_arms(current):
        primitives.append(_primitive("arms", "diagonal", 0.74, sides=("both",)))

    if not primitives:
        lead = _lead_arm_primitive(left_dx, left_dy, right_dx, right_dy)
        if lead:
            primitives.append(lead)

    return primitives


def _leg_primitives(previous: PoseFeatures, current: PoseFeatures) -> list[MotionPrimitive]:
    left = _delta(previous.left_knee_angle, current.left_knee_angle)
    right = _delta(previous.right_knee_angle, current.right_knee_angle)
    center_dy = current.center_y - previous.center_y

    if left is not None and right is not None:
        if left < -10 and right < -10:
            name = "bend_low" if center_dy > 0.12 else "bend"
            return [_primitive("legs", name, _average_score(left, right, 9.0, 28.0), sides=("both",))]
        if left > 10 and right > 10:
            name = "extend_rise" if center_dy < -0.08 else "extend"
            return [_primitive("legs", name, _average_score(left, right, 9.0, 28.0), sides=("both",))]

    candidates: list[MotionPrimitive] = []
    for side, value in (("left", left), ("right", right)):
        if value is None:
            continue
        if value < -12:
            candidates.append(_primitive("legs", "single_bend", _score(abs(value), 10.0, 30.0), sides=(side,)))
        elif value > 12:
            candidates.append(_primitive("legs", "single_extend", _score(value, 10.0, 30.0), sides=(side,)))
    return candidates


def _footwork_primitives(previous: PoseFeatures, current: PoseFeatures) -> list[MotionPrimitive]:
    center_dx = current.center_x - previous.center_x
    left_dx = _delta(previous.left_ankle_x, current.left_ankle_x)
    right_dx = _delta(previous.right_ankle_x, current.right_ankle_x)
    width_delta = _delta(previous.foot_distance, current.foot_distance)
    primitives: list[MotionPrimitive] = []

    if abs(center_dx) > 0.12 and _feet_follow_direction(left_dx, right_dx, center_dx):
        primitives.append(
            _primitive(
                "footwork",
                "side_step",
                _score(abs(center_dx), 0.1, 0.28),
                direction="right" if center_dx > 0 else "left",
            ),
        )

    if width_delta is not None and width_delta > 0.12:
        primitives.append(_primitive("footwork", "open_step", _score(width_delta, 0.1, 0.26)))
    elif width_delta is not None and width_delta < -0.12:
        primitives.append(_primitive("footwork", "close_step", _score(abs(width_delta), 0.1, 0.26)))

    if not primitives and abs(center_dx) < 0.08:
        primitives.append(_primitive("footwork", "in_place", 0.35))

    return primitives


def _primitive(
    scope: str,
    name: str,
    score: float,
    direction: str | None = None,
    sides: tuple[str, ...] = (),
    evidence: dict[str, float] | None = None,
) -> MotionPrimitive:
    return MotionPrimitive(scope=scope, name=name, score=max(0.0, min(1.0, score)), direction=direction, sides=sides, evidence=evidence or {})


def _delta(previous: float | None, current: float | None) -> float | None:
    if previous is None or current is None:
        return None
    return current - previous


def _angle_delta(previous: float | None, current: float | None) -> float | None:
    delta = _delta(previous, current)
    if delta is None:
        return None
    while delta > 180:
        delta -= 360
    while delta < -180:
        delta += 360
    return delta


def _average_delta(
    first_previous: float | None,
    first_current: float | None,
    second_previous: float | None,
    second_current: float | None,
) -> float | None:
    values = [
        value
        for value in (
            _delta(first_previous, first_current),
            _delta(second_previous, second_current),
        )
        if value is not None
    ]
    if not values:
        return None
    return sum(values) / len(values)


def _score(value: float, threshold: float, full: float) -> float:
    if value <= threshold:
        return 0.0
    if full <= threshold:
        return 1.0
    return min(1.0, (value - threshold) / (full - threshold))


def _average_score(first: float | None, second: float | None, threshold: float, full: float) -> float:
    values = [abs(value) for value in (first, second) if value is not None]
    if not values:
        return 0.0
    return _score(sum(values) / len(values), threshold, full)


def _is_up(delta_y: float | None) -> bool:
    return delta_y is not None and delta_y < -0.14


def _is_down(delta_y: float | None) -> bool:
    return delta_y is not None and delta_y > 0.14


def _wrist_width_delta(previous: PoseFeatures, current: PoseFeatures) -> float | None:
    if (
        previous.left_wrist_x is None
        or previous.right_wrist_x is None
        or current.left_wrist_x is None
        or current.right_wrist_x is None
    ):
        return None
    previous_width = abs(previous.right_wrist_x - previous.left_wrist_x)
    current_width = abs(current.right_wrist_x - current.left_wrist_x)
    return current_width - previous_width


def _is_crossed(current: PoseFeatures) -> bool:
    return (
        current.left_wrist_x is not None
        and current.right_wrist_x is not None
        and current.left_wrist_x > current.center_x + 0.06
        and current.right_wrist_x < current.center_x - 0.06
    )


def _has_high_low_arms(current: PoseFeatures) -> bool:
    if current.shoulder_y is None or current.left_wrist_y is None or current.right_wrist_y is None:
        return False
    left_high = current.left_wrist_y < current.shoulder_y - 0.12
    right_high = current.right_wrist_y < current.shoulder_y - 0.12
    left_low = current.left_wrist_y > current.shoulder_y + 0.12
    right_low = current.right_wrist_y > current.shoulder_y + 0.12
    return (left_high and right_low) or (right_high and left_low)


def _lead_arm_primitive(
    left_dx: float | None,
    left_dy: float | None,
    right_dx: float | None,
    right_dy: float | None,
) -> MotionPrimitive | None:
    left_motion = _motion_size(left_dx, left_dy)
    right_motion = _motion_size(right_dx, right_dy)
    if max(left_motion, right_motion) < 0.16:
        return None
    side = "left" if left_motion >= right_motion else "right"
    dx = left_dx if side == "left" else right_dx
    dy = left_dy if side == "left" else right_dy
    direction = _arm_direction(dx, dy)
    return _primitive(
        "arms",
        "single_lead",
        _score(max(left_motion, right_motion), 0.14, 0.35),
        direction=direction,
        sides=(side,),
    )


def _motion_size(dx: float | None, dy: float | None) -> float:
    return abs(dx or 0.0) + abs(dy or 0.0)


def _arm_direction(dx: float | None, dy: float | None) -> str | None:
    if dx is None and dy is None:
        return None
    dx_value = dx or 0.0
    dy_value = dy or 0.0
    if abs(dy_value) >= abs(dx_value):
        return "up" if dy_value < 0 else "down"
    return "right" if dx_value > 0 else "left"


def _feet_follow_direction(left_dx: float | None, right_dx: float | None, center_dx: float) -> bool:
    deltas = [value for value in (left_dx, right_dx) if value is not None]
    if not deltas:
        return True
    direction = 1 if center_dx > 0 else -1
    return any(value * direction > 0.08 for value in deltas)

