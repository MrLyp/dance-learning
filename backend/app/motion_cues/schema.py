from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class PoseStep:
    label: str
    start_time: float
    end_time: float
    pose_landmarks: list[dict[str, float]]
    normalized_pose: list[dict[str, float]]
    joint_angles: dict[str, float]
    frame_path: str | None = None
    overlay_path: str | None = None

    @classmethod
    def from_step_dict(cls, step: dict[str, Any]) -> "PoseStep":
        pose = step.get("pose") or {}
        return cls(
            label=str(step.get("label") or ""),
            start_time=float(step.get("start_time") or 0),
            end_time=float(step.get("end_time") or 0),
            pose_landmarks=list(pose.get("pose_landmarks") or []),
            normalized_pose=list(pose.get("normalized_pose") or []),
            joint_angles=dict(pose.get("joint_angles") or {}),
            frame_path=str(step.get("_frame_path") or step.get("frame_path") or "") or None,
            overlay_path=str(step.get("_overlay_path") or step.get("overlay_path") or "") or None,
        )


@dataclass(frozen=True)
class CueContext:
    bpm: float
    beat_group_size: int
    video_duration: float
    dance_prompt: str = ""
    debug_dir: str | None = None
    confidence_threshold: float = 0.4


@dataclass(frozen=True)
class MotionCue:
    from_label: str | None
    to_label: str
    summary: str
    head: str
    body: str
    arms: str
    legs: str
    footwork: str
    confidence: float
    generator: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
