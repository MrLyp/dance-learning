from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class MotionPrimitive:
    scope: str
    name: str
    score: float
    direction: str | None = None
    sides: tuple[str, ...] = ()
    evidence: dict[str, float] = field(default_factory=dict)

