from pathlib import Path
from typing import Any

import cv2


def get_video_metadata(video_path: Path) -> dict[str, Any]:
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError("无法读取视频文件")

    fps = capture.get(cv2.CAP_PROP_FPS) or 0
    frame_count = capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    duration = float(frame_count / fps) if fps else 0.0
    capture.release()

    return {
        "fps": float(fps),
        "frame_count": int(frame_count),
        "width": width,
        "height": height,
        "duration": duration,
    }


def read_frame_at(video_path: Path, time_seconds: float):
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError("无法读取视频文件")

    capture.set(cv2.CAP_PROP_POS_MSEC, max(0.0, time_seconds) * 1000)
    ok, frame = capture.read()
    capture.release()
    if not ok:
        return None
    return frame


def save_frame(frame, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), frame)

