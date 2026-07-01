from __future__ import annotations

import math
import urllib.request
from typing import Any

import cv2
import numpy as np

from .config import MODELS_DIR


POSE_CONNECTIONS = [
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (11, 23),
    (12, 24),
    (23, 24),
    (23, 25),
    (25, 27),
    (24, 26),
    (26, 28),
    (27, 31),
    (28, 32),
]

ANGLE_JOINTS = {
    "left_elbow": (11, 13, 15),
    "right_elbow": (12, 14, 16),
    "left_shoulder": (13, 11, 23),
    "right_shoulder": (14, 12, 24),
    "left_knee": (23, 25, 27),
    "right_knee": (24, 26, 28),
    "left_hip": (11, 23, 25),
    "right_hip": (12, 24, 26),
}

POSE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task"
)
POSE_MODEL_PATH = MODELS_DIR / "pose_landmarker_lite.task"


class PoseDetector:
    def __init__(self) -> None:
        self.available = False
        self.error: str | None = None
        self._mp = None
        self._landmarker = None

        try:
            import mediapipe as mp
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision

            _ensure_pose_model()
            self._mp = mp
            options = vision.PoseLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_path=str(POSE_MODEL_PATH)),
                running_mode=vision.RunningMode.IMAGE,
                num_poses=1,
                min_pose_detection_confidence=0.5,
                min_pose_presence_confidence=0.5,
                min_tracking_confidence=0.5,
                output_segmentation_masks=False,
            )
            self._landmarker = vision.PoseLandmarker.create_from_options(options)
            self.available = True
        except Exception as exc:  # pragma: no cover - used as runtime fallback.
            self.error = str(exc)

    def close(self) -> None:
        if self._landmarker is not None:
            self._landmarker.close()

    def detect(self, frame) -> dict[str, Any]:
        if not self.available or self._landmarker is None or self._mp is None:
            return {
                "available": False,
                "error": self.error or "mediapipe 不可用",
                "pose_landmarks": [],
                "normalized_pose": [],
                "joint_angles": {},
                "hand_landmarks": {"left": [], "right": []},
                "face_landmarks": [],
            }

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect(image)
        first_pose = result.pose_landmarks[0] if result.pose_landmarks else None
        pose_landmarks = _landmarks_to_dicts(first_pose)
        normalized_pose = _normalize_pose(pose_landmarks)

        return {
            "available": True,
            "pose_landmarks": pose_landmarks,
            "normalized_pose": normalized_pose,
            "joint_angles": _joint_angles(pose_landmarks),
            "hand_landmarks": {"left": [], "right": []},
            "face_landmarks": [],
        }

    def draw_overlay(self, frame, pose: dict[str, Any]):
        overlay = frame.copy()
        height, width = overlay.shape[:2]
        landmarks = pose.get("pose_landmarks") or []

        if not landmarks:
            cv2.putText(
                overlay,
                "No pose detected",
                (24, 44),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 90, 220),
                2,
                cv2.LINE_AA,
            )
            return overlay

        for start, end in POSE_CONNECTIONS:
            if start >= len(landmarks) or end >= len(landmarks):
                continue
            start_point = _pixel_point(landmarks[start], width, height)
            end_point = _pixel_point(landmarks[end], width, height)
            if start_point and end_point:
                cv2.line(overlay, start_point, end_point, (0, 190, 180), 4, cv2.LINE_AA)

        for landmark in landmarks:
            point = _pixel_point(landmark, width, height)
            if point:
                cv2.circle(overlay, point, 5, (240, 92, 72), -1, cv2.LINE_AA)

        return overlay


def _ensure_pose_model() -> None:
    if POSE_MODEL_PATH.exists():
        return
    POSE_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(POSE_MODEL_URL, POSE_MODEL_PATH)


def _landmarks_to_dicts(landmark_list, max_points: int | None = None) -> list[dict[str, float]]:
    if landmark_list is None:
        return []

    landmarks = landmark_list.landmark if hasattr(landmark_list, "landmark") else landmark_list
    if max_points is not None:
        landmarks = landmarks[:max_points]

    points = []
    for landmark in landmarks:
        points.append(
            {
                "x": float(landmark.x),
                "y": float(landmark.y),
                "z": float(landmark.z),
                "visibility": float(getattr(landmark, "visibility", 1.0)),
            }
        )
    return points


def _normalize_pose(landmarks: list[dict[str, float]]) -> list[dict[str, float]]:
    if len(landmarks) < 25:
        return []

    left_hip = np.array([landmarks[23]["x"], landmarks[23]["y"]])
    right_hip = np.array([landmarks[24]["x"], landmarks[24]["y"]])
    left_shoulder = np.array([landmarks[11]["x"], landmarks[11]["y"]])
    right_shoulder = np.array([landmarks[12]["x"], landmarks[12]["y"]])

    center = (left_hip + right_hip) / 2.0
    shoulder_width = float(np.linalg.norm(left_shoulder - right_shoulder))
    hip_width = float(np.linalg.norm(left_hip - right_hip))
    scale = max(shoulder_width, hip_width, 1e-4)

    normalized = []
    for landmark in landmarks:
        normalized.append(
            {
                "x": float((landmark["x"] - center[0]) / scale),
                "y": float((landmark["y"] - center[1]) / scale),
                "z": float(landmark["z"] / scale),
                "visibility": landmark["visibility"],
            }
        )
    return normalized


def _joint_angles(landmarks: list[dict[str, float]]) -> dict[str, float]:
    angles: dict[str, float] = {}
    for name, (a_index, b_index, c_index) in ANGLE_JOINTS.items():
        if max(a_index, b_index, c_index) >= len(landmarks):
            continue
        angle = _angle(landmarks[a_index], landmarks[b_index], landmarks[c_index])
        if angle is not None:
            angles[name] = round(angle, 2)
    return angles


def _angle(a: dict[str, float], b: dict[str, float], c: dict[str, float]) -> float | None:
    first = np.array([a["x"] - b["x"], a["y"] - b["y"], a["z"] - b["z"]])
    second = np.array([c["x"] - b["x"], c["y"] - b["y"], c["z"] - b["z"]])
    denominator = float(np.linalg.norm(first) * np.linalg.norm(second))
    if denominator <= 1e-8:
        return None
    cosine = float(np.clip(np.dot(first, second) / denominator, -1.0, 1.0))
    return math.degrees(math.acos(cosine))


def _pixel_point(landmark: dict[str, float], width: int, height: int) -> tuple[int, int] | None:
    visibility = landmark.get("visibility", 1.0)
    if visibility < 0.25:
        return None
    return int(landmark["x"] * width), int(landmark["y"] * height)

