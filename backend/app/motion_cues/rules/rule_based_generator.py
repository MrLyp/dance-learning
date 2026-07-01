from __future__ import annotations

from ..schema import CueContext, MotionCue, PoseStep
from .cue_planner import plan_motion_cues
from .cue_realizer import realize_cue_plan
from .pose_features import PoseFeatureExtractor
from .primitive_detector import detect_motion_primitives


class RuleBasedMotionCueGenerator:
    name = "rules"

    def __init__(self) -> None:
        self.extractor = PoseFeatureExtractor()

    def generate(
        self,
        previous_step: PoseStep | None,
        current_step: PoseStep,
        context: CueContext,
    ) -> MotionCue:
        current = self.extractor.extract(current_step)

        if previous_step is None:
            return MotionCue(
                from_label=None,
                to_label=current_step.label,
                summary="以当前画面作为准备姿态，先站稳重心，再进入下一拍。",
                head="眼神先定住方向，头颈保持放松。",
                body="身体保持中轴和核心稳定，等待下一拍发力。",
                arms="手臂摆到起始位置，保持线条清楚。",
                legs="双腿保持支撑，膝盖微松，准备承接下一个动作。",
                footwork="脚下踩稳当前站位，确认重心落点。",
                confidence=current.confidence,
                generator=self.name,
            )

        previous = self.extractor.extract(previous_step)
        confidence = round(min(previous.confidence, current.confidence), 2)
        if confidence < context.confidence_threshold:
            return MotionCue(
                from_label=previous_step.label,
                to_label=current_step.label,
                summary="人体关键点不够稳定，建议结合原视频确认这一拍过渡。",
                head="头部动作识别不稳定，跟随原视频保持视线节奏。",
                body="身体轮廓不够清晰，先保证重心转换顺畅。",
                arms="手臂可能有遮挡，参考原视频确认手臂路线。",
                legs="腿部关键点不完整，注意膝盖和重心不要断掉。",
                footwork="脚步被遮挡时，优先跟住原视频的落脚节奏。",
                confidence=confidence,
                generator=self.name,
            )

        primitives = detect_motion_primitives(previous, current)
        plan = plan_motion_cues(primitives)
        cue = realize_cue_plan(plan, previous, current)

        return MotionCue(
            from_label=previous_step.label,
            to_label=current_step.label,
            summary=cue.summary,
            head=cue.head,
            body=cue.body,
            arms=cue.arms,
            legs=cue.legs,
            footwork=cue.footwork,
            confidence=confidence,
            generator=self.name,
        )

    def generate_many(
        self,
        steps: list[PoseStep],
        context: CueContext,
    ) -> list[MotionCue]:
        return [
            self.generate(
                previous_step=steps[index - 1] if index > 0 else None,
                current_step=step,
                context=context,
            )
            for index, step in enumerate(steps)
        ]
