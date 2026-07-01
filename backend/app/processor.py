from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

from .beat_detector import detect_beats, extract_audio, fallback_beats
from .config import MOTION_CUE_PROVIDER, output_dir
from .motion_cues import CueContext, PoseStep, create_motion_cue_generator
from .pose_detector import PoseDetector
from .storage import read_json, write_json
from .video_tools import get_video_metadata, read_frame_at, save_frame


def status_path(job_id: str) -> Path:
    return output_dir(job_id) / "status.json"


def result_path(job_id: str) -> Path:
    return output_dir(job_id) / "result.json"


def set_status(job_id: str, status: str, progress: float, message: str, **extra: Any) -> None:
    payload = {
        "job_id": job_id,
        "status": status,
        "progress": max(0.0, min(1.0, progress)),
        "message": message,
        "updated_at": time.time(),
        **extra,
    }
    write_json(status_path(job_id), payload)


def get_status(job_id: str) -> dict[str, Any]:
    return read_json(status_path(job_id))


def get_result(job_id: str) -> dict[str, Any]:
    return read_json(result_path(job_id))


def process_video(
    job_id: str,
    video_path: Path,
    beat_group_size: int = 4,
    override_beats: list[float] | None = None,
    motion_cue_provider: str | None = None,
    dance_prompt: str = "",
) -> None:
    out_dir = output_dir(job_id)
    frames_dir = out_dir / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    try:
        set_status(job_id, "processing", 0.03, "读取视频信息")
        metadata = get_video_metadata(video_path)
        duration = float(metadata.get("duration") or 0)

        if override_beats is None:
            set_status(job_id, "processing", 0.12, "提取音频")
            audio_path = out_dir / "audio.wav"
            extract_audio(video_path, audio_path)

            set_status(job_id, "processing", 0.24, "检测音乐节拍")
            detected_bpm, detected_beats = detect_beats(audio_path)
            beats, bpm, beat_interval = _regularize_beat_grid(detected_beats, duration, detected_bpm)
            beat_source = "detected_regularized"
            raw_beat_count = len(detected_beats)
        else:
            bpm = _estimate_bpm(override_beats)
            beats = _clean_beats(override_beats, duration)
            beat_interval = _beat_interval(beats, bpm)
            beat_source = "manual"
            raw_beat_count = len(override_beats)

        if not beats:
            beats = fallback_beats(duration)
            bpm = _estimate_bpm(beats)
            beat_interval = _beat_interval(beats, bpm)
            beat_source = "fallback"
        if not beats:
            raise RuntimeError("视频时长过短，无法生成节拍")

        beat_group_size = 8 if beat_group_size == 8 else 4
        segments = _beat_segments(beats, duration, beat_interval)
        detector = PoseDetector()
        steps = []

        for index, segment in enumerate(segments):
            beat_time = segment["time"]
            progress = 0.3 + 0.65 * ((index + 1) / len(segments))
            set_status(job_id, "processing", progress, f"生成第 {index + 1} 个节拍动作")

            frame = read_frame_at(video_path, beat_time)
            if frame is None and duration > 0:
                frame = read_frame_at(video_path, max(0.0, min(beat_time, duration - 0.05)))
            if frame is None:
                continue

            label = _beat_label(index, beat_group_size)
            frame_name = f"beat_{index + 1:04d}.jpg"
            overlay_name = f"beat_{index + 1:04d}_pose.jpg"
            frame_path = frames_dir / frame_name
            overlay_path = frames_dir / overlay_name

            pose = detector.detect(frame)
            overlay = detector.draw_overlay(frame, pose)
            save_frame(frame, frame_path)
            save_frame(overlay, overlay_path)

            steps.append(
                {
                    "index": index + 1,
                    "label": label,
                    "beat_time": round(float(beat_time), 3),
                    "start_time": segment["start_time"],
                    "end_time": segment["end_time"],
                    "frame_url": f"/media/outputs/{job_id}/frames/{frame_name}",
                    "overlay_url": f"/media/outputs/{job_id}/frames/{overlay_name}",
                    "_frame_path": str(frame_path),
                    "_overlay_path": str(overlay_path),
                    "pose": pose,
                }
            )

        detector.close()
        motion_cue_provider = _normalize_motion_cue_provider(motion_cue_provider or MOTION_CUE_PROVIDER)
        dance_prompt = _clean_dance_prompt(dance_prompt)
        cue_context = CueContext(
            bpm=float(bpm),
            beat_group_size=beat_group_size,
            video_duration=duration,
            dance_prompt=dance_prompt,
            debug_dir=str(out_dir / "debug"),
        )
        cue_generator = create_motion_cue_generator(motion_cue_provider)
        pose_steps = [PoseStep.from_step_dict(step) for step in steps]
        set_status(job_id, "processing", 0.96, "批量生成动作要领")
        motion_cues = cue_generator.generate_many(pose_steps, cue_context)
        if len(motion_cues) != len(steps):
            raise RuntimeError("动作要领数量与节拍数量不一致")
        for step, cue in zip(steps, motion_cues):
            step["transition"] = cue.to_dict()
            step.pop("_frame_path", None)
            step.pop("_overlay_path", None)

        result = {
            "job_id": job_id,
            "source_video_url": f"/media/uploads/{job_id}/{video_path.name}",
            "video": metadata,
            "bpm": round(float(bpm), 2),
            "beat_group_size": beat_group_size,
            "beat_analysis": {
                "source": beat_source,
                "raw_beat_count": raw_beat_count,
                "generated_beat_count": len(segments),
                "beat_interval": round(float(beat_interval), 3),
                "detected_start_time": segments[0]["start_time"] if segments else 0,
                "detected_end_time": segments[-1]["end_time"] if segments else 0,
                "motion_cue_provider": motion_cue_provider,
                "dance_prompt": dance_prompt,
            },
            "beats": [
                {
                    "index": index + 1,
                    "label": _beat_label(index, beat_group_size),
                    "time": segment["time"],
                    "start_time": segment["start_time"],
                    "end_time": segment["end_time"],
                    "duration": round(float(segment["end_time"] - segment["start_time"]), 3),
                }
                for index, segment in enumerate(segments)
            ],
            "steps": steps,
        }
        write_json(result_path(job_id), result)
        set_status(job_id, "completed", 1.0, "分析完成", result_url=f"/api/jobs/{job_id}/result")
    except Exception as exc:
        set_status(job_id, "failed", 1.0, str(exc))


def _clean_beats(beats: list[float], duration: float) -> list[float]:
    clean = sorted({round(float(beat), 3) for beat in beats if 0 <= float(beat) <= duration + 0.05})
    return [beat for beat in clean if beat <= duration]


def _normalize_motion_cue_provider(provider: str) -> str:
    normalized = provider.strip().lower()
    if normalized in {"llm", "doubao", "doubao_llm"}:
        return "llm"
    return "rules"


def _clean_dance_prompt(prompt: str) -> str:
    return " ".join(prompt.split())[:1200]


def _regularize_beat_grid(beats: list[float], duration: float, bpm: float) -> tuple[list[float], float, float]:
    clean = _clean_beats(beats, duration)
    interval = _beat_interval(clean, bpm)
    if not clean:
        generated = fallback_beats(duration, interval)
        return generated, _estimate_bpm(generated), interval

    anchor = clean[0]
    last_detected = clean[-1]
    generated: list[float] = []
    current = anchor
    while current <= last_detected + interval * 0.25 and current < duration - 0.001:
        generated.append(round(current, 3))
        current += interval

    generated = _clean_beats(generated, duration)
    if not generated:
        generated = [anchor]
    return generated, 60.0 / interval if interval > 0 else bpm, interval


def _beat_interval(beats: list[float], bpm: float) -> float:
    intervals = [right - left for left, right in zip(beats, beats[1:]) if right > left]
    plausible = [interval for interval in intervals if 0.2 <= interval <= 2.5]
    if plausible:
        plausible.sort()
        return plausible[len(plausible) // 2]
    if bpm > 0:
        interval = 60.0 / bpm
        if 0.2 <= interval <= 2.5:
            return interval
    return 0.5


def _beat_segments(beats: list[float], duration: float, interval: float) -> list[dict[str, float]]:
    if not beats:
        return []

    boundaries: list[float] = []
    first_gap = beats[1] - beats[0] if len(beats) > 1 else interval
    boundaries.append(max(0.0, beats[0] - first_gap / 2.0))

    for left, right in zip(beats, beats[1:]):
        boundaries.append((left + right) / 2.0)

    last_gap = beats[-1] - beats[-2] if len(beats) > 1 else interval
    boundaries.append(min(duration, beats[-1] + last_gap / 2.0))

    segments = []
    for index, beat in enumerate(beats):
        start = max(0.0, min(duration, boundaries[index]))
        end = max(start, min(duration, boundaries[index + 1]))
        if end <= start and duration > start:
            end = min(duration, start + max(0.08, interval / 2.0))
        segments.append(
            {
                "time": round(float(beat), 3),
                "start_time": round(float(start), 3),
                "end_time": round(float(end), 3),
            }
        )
    return segments


def _estimate_bpm(beats: list[float]) -> float:
    clean = _clean_beats(beats, max(beats) if beats else 0)
    if len(clean) < 2:
        return 120.0
    intervals = [right - left for left, right in zip(clean, clean[1:]) if right > left]
    if not intervals:
        return 120.0
    average = sum(intervals) / len(intervals)
    return 60.0 / average if average > 0 else 120.0


def _beat_label(index: int, group_size: int) -> str:
    group = index // group_size + 1
    beat = index % group_size + 1
    return f"{group}-{beat}"
