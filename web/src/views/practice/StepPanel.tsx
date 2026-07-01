import type { MotionCue, Step } from "../../types";

interface StepPanelProps {
  step?: Step;
  bpm: number;
  panelHeight: number | null;
}

export function StepPanel({ step, bpm, panelHeight }: StepPanelProps) {
  const cue = step?.transition;
  const cueRows = cue ? cueSections(cue) : [];

  return (
    <aside className="step-panel" style={panelHeight ? { height: panelHeight } : undefined}>
      <div className="step-header">
        <div>
          <p className="eyebrow">Beat</p>
          <h2>{step?.label ?? "--"}</h2>
        </div>
        <div className="step-badges">
          <span className="bpm-pill">{bpm} BPM</span>
          {cue && <span className={`source-pill ${cueSourceClass(cue.generator)}`}>来源：{cueSourceLabel(cue.generator)}</span>}
        </div>
      </div>

      {cue ? (
        <>
          <div className="cue-summary">
            <span>动作转换</span>
            <strong>{cue.summary}</strong>
          </div>
          <div className="cue-list">
            {cueRows.map((item) => (
              <div className="cue-item" key={item.label}>
                <span className="cue-label">{item.label}</span>
                <p className="cue-text">{item.text}</p>
              </div>
            ))}
          </div>
          <div className="cue-meta">
            <span>{cueSourceDetail(cue.generator)}</span>
            <span>{Math.round(cue.confidence * 100)}%</span>
          </div>
        </>
      ) : (
        <div className="empty-state">
          {step ? "暂无动作要领，重新分析视频后生成。" : "选择一个节拍查看动作要领。"}
        </div>
      )}
    </aside>
  );
}

function cueSections(cue: MotionCue): Array<{ label: string; text: string }> {
  return [
    {
      label: "头部",
      text: cue.head,
    },
    {
      label: "身体",
      text: cue.body,
    },
    {
      label: "手臂",
      text: cue.arms,
    },
    {
      label: "腿部",
      text: cue.legs,
    },
    {
      label: "脚步",
      text: cue.footwork,
    },
  ];
}

function cueSourceLabel(generator: string): string {
  if (isRulesSource(generator)) {
    return "Rules";
  }
  if (generator.startsWith("llm:")) {
    return "LLM";
  }
  return generator || "--";
}

function cueSourceClass(generator: string): string {
  return isRulesSource(generator) ? "rules" : "llm";
}

function cueSourceDetail(generator: string): string {
  if (generator === "llm:doubao:image_batch") {
    return "Doubao LLM · image batch";
  }
  if (generator === "llm:doubao:batch") {
    return "Doubao LLM · batch";
  }
  if (generator === "llm:doubao") {
    return "Doubao LLM";
  }
  if (generator.includes("missing_item")) {
    return "Rules fallback · missing item";
  }
  if (generator.includes("missing_key")) {
    return "Rules fallback · missing key";
  }
  if (generator.includes("request_failed")) {
    return "Rules fallback · request failed";
  }
  if (generator.includes("low_confidence")) {
    return "Rules fallback · low confidence";
  }
  if (generator.includes("rules_init")) {
    return "Rules · first beat";
  }
  if (generator === "rules") {
    return "Rules";
  }
  return generator;
}

function isRulesSource(generator: string): boolean {
  return generator === "rules" || generator.includes("_rules") || generator.includes(":rules");
}
