from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import cv2

from ...config import DOUBAO_API_KEY, DOUBAO_BASE_URL, DOUBAO_BATCH_SIZE, DOUBAO_MODEL, DOUBAO_TIMEOUT_SECONDS
from ..schema import CueContext, MotionCue, PoseStep


class DoubaoMotionCueGenerator:
    name = "llm:doubao:image_batch"

    def generate(
        self,
        previous_step: PoseStep | None,
        current_step: PoseStep,
        context: CueContext,
    ) -> MotionCue:
        steps = [current_step] if previous_step is None else [previous_step, current_step]
        return self.generate_many(steps, context)[-1]

    def generate_many(
        self,
        steps: list[PoseStep],
        context: CueContext,
    ) -> list[MotionCue]:
        if not steps:
            return []
        if not DOUBAO_API_KEY:
            raise RuntimeError("未配置 DOUBAO_API_KEY，无法使用 LLM 生成动作要领")

        cues: list[MotionCue | None] = [None] * len(steps)
        for start in range(0, len(steps), DOUBAO_BATCH_SIZE):
            end = min(len(steps), start + DOUBAO_BATCH_SIZE)
            indices = list(range(start, end))
            content = _build_batch_content(context, steps, indices)
            payload = _request_doubao_json(
                content,
                max_output_tokens=max(1600, min(6000, 900 + 520 * len(indices))),
                context=context,
                batch_name=f"{steps[indices[0]].label}_to_{steps[indices[-1]].label}",
            )
            response_items = _response_items(payload, expected_count=len(indices))
            response_by_label = {str(item.get("to_label") or ""): item for item in response_items}

            for offset, index in enumerate(indices):
                item = response_by_label.get(steps[index].label) or response_items[offset]
                cues[index] = _motion_cue_from_item(
                    item=item,
                    previous_step=steps[index - 1] if index > 0 else None,
                    current_step=steps[index],
                    generator=self.name,
                )

        if any(cue is None for cue in cues):
            raise RuntimeError("LLM 未返回完整动作要领")
        return [cue for cue in cues if cue is not None]


def _build_batch_content(context: CueContext, steps: list[PoseStep], indices: list[int]) -> list[dict[str, Any]]:
    image_indices = _image_indices_for_batch(indices)
    prompt_payload = {
        "task": "根据节拍图片生成舞蹈跟练动作要领。",
        "dance_context": context.dance_prompt or "未提供额外舞蹈说明，请使用通用舞蹈教学表达。",
        "rules": [
            "只输出 JSON 对象，不要 Markdown，不要解释。",
            "必须输出严格 JSON：key 和字符串 value 都使用英文双引号；不能使用单引号、尾随逗号、注释、None、NaN。",
            "输出格式必须是 {\"items\":[...]}，items 数量、顺序、to_label 必须和 cues 一致。",
            "每个 item 必须包含 to_label, summary, head, body, arms, legs, footwork 七个字符串字段。",
            "第一拍是起始姿态说明；其他拍根据 from_label 图片到 to_label 图片的变化写动作过渡。",
            "必须观察图片里人物的真实动作，不要写坐标、角度、算法、检测结果。",
            "文案面向舞蹈跟练，突出最重要的动作路线、发力、重心和节奏，不要机械罗列左右手脚。",
            "每个字段一句短中文，summary 不超过 24 个字，其他字段不超过 36 个字。",
        ],
        "context": {"bpm": round(context.bpm, 2), "group": context.beat_group_size},
        "images": [
            {
                "label": steps[index].label,
                "role": "beat_frame",
                "time_range": [round(steps[index].start_time, 3), round(steps[index].end_time, 3)],
            }
            for index in image_indices
        ],
        "cues": [
            {
                "from_label": steps[index - 1].label if index > 0 else None,
                "to_label": steps[index].label,
                "image_labels": [steps[index].label] if index == 0 else [steps[index - 1].label, steps[index].label],
                "instruction": "start_pose" if index == 0 else "transition_from_previous_beat",
            }
            for index in indices
        ],
    }

    content: list[dict[str, Any]] = [{"type": "input_text", "text": json.dumps(prompt_payload, ensure_ascii=False)}]
    for index in image_indices:
        content.append({"type": "input_text", "text": f"beat_frame label={steps[index].label}"})
        content.append({"type": "input_image", "image_url": _image_data_url(steps[index])})
    return content


def _image_indices_for_batch(indices: list[int]) -> list[int]:
    if not indices:
        return []
    first = max(0, indices[0] - 1)
    last = indices[-1]
    return list(range(first, last + 1))


def _image_data_url(step: PoseStep) -> str:
    if not step.frame_path:
        raise RuntimeError(f"节拍 {step.label} 缺少图片路径，无法使用 LLM 生成")

    path = Path(step.frame_path)
    if not path.exists():
        raise RuntimeError(f"节拍图片不存在：{path}")

    image = cv2.imread(str(path))
    if image is None:
        data = path.read_bytes()
    else:
        height, width = image.shape[:2]
        max_side = 768
        scale = min(1.0, max_side / max(height, width))
        if scale < 1.0:
            image = cv2.resize(image, (int(width * scale), int(height * scale)), interpolation=cv2.INTER_AREA)
        ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
        if not ok:
            raise RuntimeError(f"节拍图片编码失败：{path}")
        data = encoded.tobytes()

    return "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")


def _request_doubao_json(
    content: list[dict[str, Any]],
    max_output_tokens: int = 1200,
    context: CueContext | None = None,
    batch_name: str = "batch",
) -> dict[str, Any]:
    first_text = _call_doubao_text(content, max_output_tokens)
    try:
        return _parse_json_object(first_text)
    except json.JSONDecodeError as exc:
        _write_debug_text(context, f"{batch_name}_invalid_json_first.txt", first_text)
        retry_text = _call_doubao_text(_retry_content(content), max_output_tokens)
        try:
            return _parse_json_object(retry_text)
        except json.JSONDecodeError as retry_exc:
            _write_debug_text(context, f"{batch_name}_invalid_json_retry.txt", retry_text)
            raise ValueError(
                "LLM 返回的动作要领不是合法 JSON，已重试仍失败；"
                f"first_error={exc.msg} at {exc.pos}, retry_error={retry_exc.msg} at {retry_exc.pos}"
            ) from retry_exc


def _call_doubao_text(content: list[dict[str, Any]], max_output_tokens: int) -> str:
    from openai import OpenAI

    client = OpenAI(
        base_url=DOUBAO_BASE_URL,
        api_key=DOUBAO_API_KEY,
        timeout=DOUBAO_TIMEOUT_SECONDS,
        max_retries=0,
    )
    response = client.responses.create(
        model=DOUBAO_MODEL,
        max_output_tokens=max_output_tokens,
        extra_body={"thinking": {"type": "disabled"}},
        input=[
            {
                "role": "user",
                "content": content,
            },
        ],
    )
    return _response_text(response)


def _retry_content(content: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "type": "input_text",
            "text": (
                "严格重新生成：只输出一个可以被 json.loads 直接解析的 JSON 对象。"
                "不要 Markdown，不要代码块，不要解释。所有 key 和字符串 value 必须用英文双引号。"
                "不要尾随逗号，不要 None/NaN。schema 仍为 {\"items\":[...]}"
            ),
        },
        *content,
    ]


def _write_debug_text(context: CueContext | None, filename: str, text: str) -> None:
    if not context or not context.debug_dir:
        return
    safe_name = "".join(char if char.isalnum() or char in {"_", "-", "."} else "_" for char in filename)
    debug_dir = Path(context.debug_dir)
    debug_dir.mkdir(parents=True, exist_ok=True)
    (debug_dir / safe_name).write_text(text, encoding="utf-8")


def _response_items(payload: dict[str, Any], expected_count: int) -> list[dict[str, Any]]:
    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("LLM response missing items array")
    result = [item for item in items if isinstance(item, dict)]
    if len(result) != len(items):
        raise ValueError("LLM response contains non-object items")
    if len(result) != expected_count:
        raise ValueError(f"LLM response item count mismatch: expected {expected_count}, got {len(result)}")
    return result


def _motion_cue_from_item(
    item: dict[str, Any],
    previous_step: PoseStep | None,
    current_step: PoseStep,
    generator: str,
) -> MotionCue:
    return MotionCue(
        from_label=previous_step.label if previous_step else None,
        to_label=current_step.label,
        summary=_required_text(item, "summary", 70),
        head=_required_text(item, "head", 70),
        body=_required_text(item, "body", 90),
        arms=_required_text(item, "arms", 90),
        legs=_required_text(item, "legs", 90),
        footwork=_required_text(item, "footwork", 90),
        confidence=1.0,
        generator=generator,
    )


def _required_text(item: dict[str, Any], key: str, max_length: int) -> str:
    value = item.get(key)
    if not isinstance(value, str):
        raise ValueError(f"LLM response item missing string field: {key}")
    text = " ".join(value.replace("\n", " ").split())
    if not text:
        raise ValueError(f"LLM response item has empty field: {key}")
    if len(text) <= max_length:
        return text
    return text[: max_length - 1].rstrip("，。；、 ") + "。"


def _response_text(response: Any) -> str:
    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text.strip():
        return output_text

    output = getattr(response, "output", None)
    if isinstance(output, list):
        chunks: list[str] = []
        for item in output:
            for content in getattr(item, "content", []) or []:
                text = getattr(content, "text", None)
                if isinstance(text, str):
                    chunks.append(text)
        if chunks:
            return "\n".join(chunks)

    return str(response)


def _parse_json_object(text: str) -> dict[str, Any]:
    clean = text.strip()
    if clean.startswith("```"):
        clean = clean.strip("`")
        if clean.startswith("json"):
            clean = clean[4:].strip()

    try:
        payload = json.loads(clean)
    except json.JSONDecodeError:
        start = clean.find("{")
        end = clean.rfind("}")
        if start < 0 or end <= start:
            raise
        payload = json.loads(clean[start : end + 1])

    if not isinstance(payload, dict):
        raise ValueError("LLM response is not a JSON object")
    return payload
