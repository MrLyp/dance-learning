from __future__ import annotations

from .generator import MotionCueGenerator
from .rules.rule_based_generator import RuleBasedMotionCueGenerator


def create_motion_cue_generator(provider: str = "rules") -> MotionCueGenerator:
    normalized = provider.strip().lower()
    if normalized == "rules":
        return RuleBasedMotionCueGenerator()
    if normalized in {"llm", "doubao", "doubao_llm", "hybrid"}:
        from .llm import DoubaoMotionCueGenerator

        return DoubaoMotionCueGenerator()
    raise ValueError(f"Unsupported motion cue provider: {provider}")
