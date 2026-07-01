from __future__ import annotations

from typing import Protocol

from .schema import CueContext, MotionCue, PoseStep


class MotionCueGenerator(Protocol):
    def generate(
        self,
        previous_step: PoseStep | None,
        current_step: PoseStep,
        context: CueContext,
    ) -> MotionCue:
        ...

    def generate_many(
        self,
        steps: list[PoseStep],
        context: CueContext,
    ) -> list[MotionCue]:
        ...
