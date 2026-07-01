from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import DATA_DIR, OUTPUTS_DIR, upload_dir
from .processor import get_result, get_status, process_video, set_status
from .storage import read_json, write_json


app = FastAPI(title="Dance Learning MVP", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/media", StaticFiles(directory=DATA_DIR), name="media")


class BeatUpdate(BaseModel):
    beats: list[float] = Field(min_length=1)
    beat_group_size: int = 4


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/history")
def analysis_history() -> dict[str, list[dict[str, Any]]]:
    return {"items": list_history_items()}


@app.delete("/api/history")
def clear_history() -> dict[str, bool]:
    if OUTPUTS_DIR.exists():
        shutil.rmtree(OUTPUTS_DIR)
    return {"ok": True}


@app.post("/api/upload")
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    beat_group_size: int = Form(4),
    motion_cue_provider: str = Form("rules"),
    dance_prompt: str = Form(""),
) -> dict[str, str]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="缺少文件名")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".mp4", ".mov", ".m4v", ".webm", ".avi", ".mkv"}:
        raise HTTPException(status_code=400, detail="请上传常见视频格式文件")

    job_id = uuid.uuid4().hex[:12]
    target_dir = upload_dir(job_id)
    target_path = target_dir / f"source{suffix}"

    with target_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    motion_cue_provider = normalize_motion_cue_provider(motion_cue_provider)
    dance_prompt = clean_dance_prompt(dance_prompt)

    write_json(
        target_dir / "metadata.json",
        {
            "original_filename": file.filename,
            "path": str(target_path),
            "motion_cue_provider": motion_cue_provider,
            "dance_prompt": dance_prompt,
        },
    )
    set_status(job_id, "queued", 0.0, "任务已创建")
    background_tasks.add_task(
        process_video,
        job_id,
        target_path,
        beat_group_size,
        None,
        motion_cue_provider,
        dance_prompt,
    )

    return {"job_id": job_id, "status_url": f"/api/jobs/{job_id}/status"}


@app.get("/api/jobs/{job_id}/status")
def job_status(job_id: str) -> dict:
    status = get_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail="任务不存在")
    return status


@app.get("/api/jobs/{job_id}/result")
def job_result(job_id: str) -> dict:
    result = get_result(job_id)
    if not result:
        raise HTTPException(status_code=404, detail="结果尚未生成")
    return result


@app.patch("/api/jobs/{job_id}/beats")
def update_beats(job_id: str, payload: BeatUpdate, background_tasks: BackgroundTasks) -> dict[str, str]:
    status = get_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail="任务不存在")

    upload_root = DATA_DIR / "uploads" / job_id
    videos = [path for path in upload_root.iterdir() if path.name.startswith("source.")]
    if not videos:
        raise HTTPException(status_code=404, detail="找不到原始视频")

    result = get_result(job_id)
    beat_analysis = result.get("beat_analysis") if result else {}
    motion_cue_provider = normalize_motion_cue_provider(str((beat_analysis or {}).get("motion_cue_provider") or "rules"))
    dance_prompt = clean_dance_prompt(str((beat_analysis or {}).get("dance_prompt") or ""))

    set_status(job_id, "queued", 0.0, "节拍已更新，准备重新生成动作")
    background_tasks.add_task(
        process_video,
        job_id,
        videos[0],
        payload.beat_group_size,
        payload.beats,
        motion_cue_provider,
        dance_prompt,
    )
    return {"job_id": job_id, "status_url": f"/api/jobs/{job_id}/status"}


def normalize_motion_cue_provider(provider: str) -> str:
    normalized = provider.strip().lower()
    if normalized in {"llm", "doubao", "doubao_llm"}:
        return "llm"
    return "rules"


def clean_dance_prompt(prompt: str) -> str:
    return " ".join(prompt.split())[:1200]


def list_history_items() -> list[dict[str, Any]]:
    if not OUTPUTS_DIR.exists():
        return []

    items: list[dict[str, Any]] = []
    for result_file in OUTPUTS_DIR.glob("*/result.json"):
        result = read_json(result_file)
        if not result:
            continue

        job_id = str(result.get("job_id") or result_file.parent.name)
        status = read_json(result_file.parent / "status.json")
        video = result.get("video") if isinstance(result.get("video"), dict) else {}
        beat_analysis = result.get("beat_analysis") if isinstance(result.get("beat_analysis"), dict) else {}
        steps = result.get("steps") if isinstance(result.get("steps"), list) else []
        updated_at = float(status.get("updated_at") or result_file.stat().st_mtime)
        items.append(
            {
                "job_id": job_id,
                "updated_at": updated_at,
                "result_url": f"/api/jobs/{job_id}/result",
                "bpm": result.get("bpm"),
                "beat_group_size": result.get("beat_group_size"),
                "step_count": len(steps),
                "duration": video.get("duration"),
                "motion_cue_provider": beat_analysis.get("motion_cue_provider"),
                "dance_prompt": beat_analysis.get("dance_prompt") or "",
            }
        )

    return sorted(items, key=lambda item: float(item.get("updated_at") or 0), reverse=True)
