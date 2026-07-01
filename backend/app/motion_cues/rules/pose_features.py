from __future__ import annotations

from dataclasses import dataclass
from math import atan2, degrees

from ..schema import PoseStep


NOSE = 0
LEFT_SHOULDER = 11
RIGHT_SHOULDER = 12
LEFT_ELBOW = 13
RIGHT_ELBOW = 14
LEFT_WRIST = 15
RIGHT_WRIST = 16
LEFT_HIP = 23
RIGHT_HIP = 24
LEFT_KNEE = 25
RIGHT_KNEE = 26
LEFT_ANKLE = 27
RIGHT_ANKLE = 28


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    z: float
    visibility: float = 1.0


@dataclass(frozen=True)
class PoseFeatures:
    confidence: float
    center_x: float
    center_y: float
    shoulder_x: float | None
    head_x: float | None
    head_y: float | None
    shoulder_y: float | None
    shoulder_width: float | None
    shoulder_angle: float | None
    hip_width: float | None
    hip_angle: float | None
    torso_lean_x: float | None
    left_wrist_x: float | None
    left_wrist_y: float | None
    right_wrist_x: float | None
    right_wrist_y: float | None
    left_elbow_angle: float | None
    right_elbow_angle: float | None
    left_knee_angle: float | None
    right_knee_angle: float | None
    left_ankle_x: float | None
    left_ankle_y: float | None
    right_ankle_x: float | None
    right_ankle_y: float | None
    foot_distance: float | None


class PoseFeatureExtractor:
    def extract(self, step: PoseStep) -> PoseFeatures:
        points = step.normalized_pose or step.pose_landmarks
        visible_points = [point for point in points if float(point.get("visibility", 1.0)) >= 0.25]
        confidence = min(1.0, len(visible_points) / 33.0)

        left_hip = _point(points, LEFT_HIP)
        right_hip = _point(points, RIGHT_HIP)
        center = _midpoint(left_hip, right_hip) or Point(0.0, 0.0, 0.0, 0.0)
        left_shoulder = _point(points, LEFT_SHOULDER)
        right_shoulder = _point(points, RIGHT_SHOULDER)
        shoulder = _midpoint(left_shoulder, right_shoulder)
        left_ankle = _point(points, LEFT_ANKLE)
        right_ankle = _point(points, RIGHT_ANKLE)

        foot_distance = None
        if left_ankle and right_ankle:
            foot_distance = abs(left_ankle.x - right_ankle.x)

        return PoseFeatures(
            confidence=confidence,
            center_x=center.x,
            center_y=center.y,
            shoulder_x=shoulder.x if shoulder else None,
            head_x=_value(_point(points, NOSE), "x"),
            head_y=_value(_point(points, NOSE), "y"),
            shoulder_y=shoulder.y if shoulder else None,
            shoulder_width=_horizontal_distance(left_shoulder, right_shoulder),
            shoulder_angle=_line_angle(left_shoulder, right_shoulder),
            hip_width=_horizontal_distance(left_hip, right_hip),
            hip_angle=_line_angle(left_hip, right_hip),
            torso_lean_x=(shoulder.x - center.x) if shoulder else None,
            left_wrist_x=_value(_point(points, LEFT_WRIST), "x"),
            left_wrist_y=_value(_point(points, LEFT_WRIST), "y"),
            right_wrist_x=_value(_point(points, RIGHT_WRIST), "x"),
            right_wrist_y=_value(_point(points, RIGHT_WRIST), "y"),
            left_elbow_angle=_angle(step, "left_elbow"),
            right_elbow_angle=_angle(step, "right_elbow"),
            left_knee_angle=_angle(step, "left_knee"),
            right_knee_angle=_angle(step, "right_knee"),
            left_ankle_x=_value(left_ankle, "x"),
            left_ankle_y=_value(left_ankle, "y"),
            right_ankle_x=_value(right_ankle, "x"),
            right_ankle_y=_value(right_ankle, "y"),
            foot_distance=foot_distance,
        )


def _point(points: list[dict[str, float]], index: int) -> Point | None:
    if index >= len(points):
        return None
    point = points[index]
    visibility = float(point.get("visibility", 1.0))
    if visibility < 0.25:
        return None
    return Point(
        x=float(point.get("x", 0.0)),
        y=float(point.get("y", 0.0)),
        z=float(point.get("z", 0.0)),
        visibility=visibility,
    )


def _midpoint(first: Point | None, second: Point | None) -> Point | None:
    if not first or not second:
        return None
    return Point(
        x=(first.x + second.x) / 2.0,
        y=(first.y + second.y) / 2.0,
        z=(first.z + second.z) / 2.0,
        visibility=min(first.visibility, second.visibility),
    )


def _horizontal_distance(first: Point | None, second: Point | None) -> float | None:
    if not first or not second:
        return None
    return abs(first.x - second.x)


def _line_angle(first: Point | None, second: Point | None) -> float | None:
    if not first or not second:
        return None
    return degrees(atan2(second.y - first.y, second.x - first.x))


def _value(point: Point | None, field: str) -> float | None:
    if not point:
        return None
    return float(getattr(point, field))


def _angle(step: PoseStep, name: str) -> float | None:
    value = step.joint_angles.get(name)
    return float(value) if isinstance(value, (int, float)) else None
