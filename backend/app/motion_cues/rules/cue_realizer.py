from __future__ import annotations

from dataclasses import dataclass

from .cue_planner import CuePlan
from .pose_features import PoseFeatures
from .primitives import MotionPrimitive


@dataclass(frozen=True)
class RealizedCue:
    summary: str
    head: str
    body: str
    arms: str
    legs: str
    footwork: str


def realize_cue_plan(plan: CuePlan, previous: PoseFeatures, current: PoseFeatures) -> RealizedCue:
    return RealizedCue(
        summary=_summary(plan),
        head=_head(plan, previous, current),
        body=_body(plan),
        arms=_arms(plan),
        legs=_legs(plan),
        footwork=_footwork(plan),
    )


def _summary(plan: CuePlan) -> str:
    phrases = [_summary_phrase(primitive) for primitive in plan.primary]
    phrases = [phrase for phrase in phrases if phrase]
    if not phrases:
        return "这一拍动作变化不大，重点是稳住节奏和身体线条。"
    if len(phrases) == 1:
        return f"这一拍重点是{phrases[0]}。"
    return f"这一拍重点是{phrases[0]}，同时配合{phrases[1]}。"


def _head(plan: CuePlan, previous: PoseFeatures, current: PoseFeatures) -> str:
    body = plan.body
    if body and body.name in {"turn_to_side", "turn_to_front", "twist"}:
        return "转身或拧身时先看准方向，头颈跟身体一起收住，不要单独甩头。"
    if body and body.name == "travel":
        return f"眼神顺着重心向{_cn_direction(body.direction)}带，头颈保持放松。"

    head_dx = _delta(previous.head_x, current.head_x)
    head_dy = _delta(previous.head_y, current.head_y)
    if head_dx is not None and abs(head_dx) > 0.1:
        return f"头部和视线轻轻向{_cn_direction('right' if head_dx > 0 else 'left')}带，别抢在身体前面。"
    if head_dy is not None and abs(head_dy) > 0.1:
        return "头部跟随身体高度轻轻调整，保持颈部松而不断。"
    return "头部保持稳定，眼神跟住主动作。"


def _body(plan: CuePlan) -> str:
    body = plan.body
    if body is None:
        return "身体保持中轴和节奏感，让手脚动作有支撑。"

    if body.name == "squat":
        return "身体下沉到低位，核心收住，膝盖和脚尖方向保持一致。"
    if body.name == "sink":
        return "身体顺势下沉，重心压稳，不要塌腰。"
    if body.name == "rise":
        return "从低位起身，脚底推地，胸口和上身自然打开。"
    if body.name == "lift":
        return "身体向上提起，保持核心稳定，动作不要散。"
    if body.name == "travel":
        return f"重心向{_cn_direction(body.direction)}移动，胯和上身一起送过去。"
    if body.name == "turn_to_side":
        return "身体从正面转向侧面，肩胸带动，转完要停稳。"
    if body.name == "turn_to_front":
        return "身体从侧面转回正面，先开肩胸，再把重心收住。"
    if body.name == "twist":
        return f"上身向{_cn_direction(body.direction)}拧转，核心收住，让手脚跟着身体走。"
    return "身体保持稳定，用核心把上下肢连起来。"


def _arms(plan: CuePlan) -> str:
    arms = plan.arms
    if arms is None:
        return "手臂保持当前线条，跟随身体节奏，不需要额外发力。"

    if arms.name == "arc_up_open":
        return "双臂从身前向旁上方划弧打开，手腕先领，肩膀放松。"
    if arms.name == "arc_down_close":
        return "双臂从高位顺势下落并收回，动作收干净。"
    if arms.name == "raise":
        return "双臂向上提起，手腕先走，肘部保持松弛。"
    if arms.name == "lower":
        return "双臂顺势落到低位，肩不要压，手位收稳。"
    if arms.name == "open":
        return "双臂向两侧打开，保持圆弧线条，别把肩顶起来。"
    if arms.name == "close":
        return "双臂向身体中线收回，手位收住但不要夹紧。"
    if arms.name == "cross":
        return "双臂收到胸前交叉或合抱，手腕放松，线条保持清楚。"
    if arms.name == "diagonal":
        return "两臂形成一高一低的斜线，注意高低关系和身体方向。"
    if arms.name == "single_lead":
        side = _side_name(arms.sides[0] if arms.sides else None)
        direction = _arm_direction_text(arms.direction)
        return f"{side}手为主{direction}，另一侧手臂保持辅助线条。"
    return "手臂跟随身体主动作，保持路线清楚。"


def _legs(plan: CuePlan) -> str:
    legs = plan.legs
    body = plan.body

    if body and body.name == "squat":
        return "双膝配合下沉，腿部保持弹性，重心压住不要晃。"
    if body and body.name == "sink":
        return "膝盖微屈承接下沉，支撑腿要稳。"
    if body and body.name == "rise":
        return "双腿向下踩住再起身，用腿部力量把身体送上来。"

    if legs is None:
        return "腿部保持支撑，膝盖微松，帮助上身动作稳定。"
    if legs.name in {"bend", "bend_low"}:
        return "双膝一起屈住，身体重量落到腿上，动作更稳。"
    if legs.name in {"extend", "extend_rise"}:
        return "双腿逐步蹬伸，把身体推出去，但不要锁死膝盖。"
    if legs.name == "single_bend":
        return f"{_side_name(legs.sides[0] if legs.sides else None)}腿屈住承重，另一侧保持辅助支撑。"
    if legs.name == "single_extend":
        return f"{_side_name(legs.sides[0] if legs.sides else None)}腿蹬伸送重心，另一侧保持稳定。"
    return "腿部保持弹性，别让重心断掉。"


def _footwork(plan: CuePlan) -> str:
    footwork = plan.footwork
    body = plan.body

    if footwork and footwork.name == "side_step":
        return f"脚下向{_cn_direction(footwork.direction)}踏步换重心，落脚要踩在节拍上。"
    if footwork and footwork.name == "open_step":
        return "脚步打开，先找到新站位，再把重心放稳。"
    if footwork and footwork.name == "close_step":
        return "脚步向中线收回，收步要干净，重心不要飘。"
    if body and body.name == "travel":
        return f"脚下先向{_cn_direction(body.direction)}找到支撑点，再把身体送过去。"
    if footwork and footwork.name == "in_place":
        return "脚下原地踏点承接节奏，重心保持清楚。"
    return "脚下踩稳当前站位，保持节拍和重心。"


def _summary_phrase(primitive: MotionPrimitive) -> str:
    name = primitive.name
    if name == "squat":
        return "身体下沉到低位"
    if name == "sink":
        return "身体顺势下沉"
    if name == "rise":
        return "从低位起身"
    if name == "lift":
        return "身体向上提起"
    if name == "travel":
        return f"重心向{_cn_direction(primitive.direction)}移动"
    if name == "turn_to_side":
        return "身体转向侧面"
    if name == "turn_to_front":
        return "身体转回正面"
    if name == "twist":
        return f"上身向{_cn_direction(primitive.direction)}拧转"
    if name == "arc_up_open":
        return "双臂划弧打开"
    if name == "arc_down_close":
        return "双臂下落收回"
    if name == "raise":
        return "双臂上提"
    if name == "lower":
        return "双臂下落"
    if name == "open":
        return "双臂打开"
    if name == "close":
        return "双臂收回"
    if name == "side_step":
        return f"向{_cn_direction(primitive.direction)}踏步换重心"
    if name == "open_step":
        return "脚步打开"
    if name == "close_step":
        return "脚步收回"
    return ""


def _delta(previous: float | None, current: float | None) -> float | None:
    if previous is None or current is None:
        return None
    return current - previous


def _cn_direction(direction: str | None) -> str:
    if direction == "right":
        return "右"
    if direction == "left":
        return "左"
    return "前方"


def _side_name(side: str | None) -> str:
    if side == "left":
        return "左"
    if side == "right":
        return "右"
    return "这一侧"


def _arm_direction_text(direction: str | None) -> str:
    if direction == "up":
        return "向上提起"
    if direction == "down":
        return "向下收落"
    if direction == "left":
        return "向左侧带出"
    if direction == "right":
        return "向右侧带出"
    return "带出动作"

