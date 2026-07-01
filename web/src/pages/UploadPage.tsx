import { useRef, useState } from "react";
import { History, Sparkles, Trash2, Upload } from "lucide-react";
import type { HistoryItem, MotionCueProvider } from "../types";

interface UploadPageProps {
  beatGroupSize: number;
  dancePrompt: string;
  historyItems: HistoryItem[];
  historyLoading: boolean;
  motionCueProvider: MotionCueProvider;
  uploading: boolean;
  onClearHistory: () => void;
  onBeatGroupSizeChange: (value: number) => void;
  onDancePromptChange: (value: string) => void;
  onOpenHistory: (item: HistoryItem) => void;
  onMotionCueProviderChange: (value: MotionCueProvider) => void;
  onUpload: (file: File) => void;
}

export function UploadPage({
  beatGroupSize,
  dancePrompt,
  historyItems,
  historyLoading,
  motionCueProvider,
  uploading,
  onClearHistory,
  onBeatGroupSizeChange,
  onDancePromptChange,
  onOpenHistory,
  onMotionCueProviderChange,
  onUpload,
}: UploadPageProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [file, setFile] = useState<File | null>(null);

  return (
    <section className="upload-layout">
      <div className="upload-panel">
        <input
          ref={inputRef}
          accept="video/*"
          className="visually-hidden"
          type="file"
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
        />

        <button className="upload-drop" type="button" onClick={() => inputRef.current?.click()}>
          <Upload size={32} />
          <span>{file ? file.name : "选择舞蹈视频"}</span>
        </button>

        <div className="segmented">
          {[4, 8].map((value) => (
            <button
              className={beatGroupSize === value ? "active" : ""}
              key={value}
              onClick={() => onBeatGroupSizeChange(value)}
              type="button"
            >
              {value} 拍
            </button>
          ))}
        </div>

        <div className="segmented">
          {[
            { label: "Rules", value: "rules" },
            { label: "LLM", value: "llm" },
          ].map((option) => (
            <button
              className={motionCueProvider === option.value ? "active" : ""}
              key={option.value}
              onClick={() => onMotionCueProviderChange(option.value as MotionCueProvider)}
              type="button"
            >
              {option.label}
            </button>
          ))}
        </div>

        {motionCueProvider === "llm" && (
          <label className="prompt-field">
            <span>
              <Sparkles size={16} />
              舞蹈说明
            </span>
            <textarea
              maxLength={1200}
              onChange={(event) => onDancePromptChange(event.target.value)}
              placeholder="例如：现代流行舞，动作干净有弹性，重拍突出胯部和手臂线条。"
              rows={4}
              value={dancePrompt}
            />
          </label>
        )}

        <button
          className="primary-button"
          disabled={!file || uploading}
          onClick={() => file && onUpload(file)}
          type="button"
        >
          <Upload size={18} />
          {uploading ? "上传中" : "开始分析"}
        </button>
      </div>

      <aside className="history-panel">
        <div className="history-header">
          <div>
            <p className="eyebrow">History</p>
            <h2>解析历史</h2>
          </div>
          <button
            className="icon-button"
            disabled={!historyItems.length}
            onClick={onClearHistory}
            title="清理历史"
            type="button"
          >
            <Trash2 size={17} />
          </button>
        </div>

        <div className="history-list">
          {historyLoading && <div className="empty-state">加载中</div>}
          {!historyLoading && !historyItems.length && <div className="empty-state">暂无历史记录。</div>}
          {!historyLoading &&
            historyItems.map((item) => (
              <button className="history-item" key={item.job_id} onClick={() => onOpenHistory(item)} type="button">
                <span className="history-icon">
                  <History size={16} />
                </span>
                <span className="history-copy">
                  <strong>{formatHistoryTitle(item)}</strong>
                  <small>{formatHistoryMeta(item)}</small>
                </span>
              </button>
            ))}
        </div>
      </aside>
    </section>
  );
}

function formatHistoryTitle(item: HistoryItem): string {
  const date = new Date(item.updated_at * 1000);
  return `${date.toLocaleDateString()} ${date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
}

function formatHistoryMeta(item: HistoryItem): string {
  const provider = item.motion_cue_provider === "llm" ? "LLM" : "Rules";
  const beats = item.step_count ? `${item.step_count} 拍` : "-- 拍";
  const bpm = item.bpm ? `${Math.round(item.bpm)} BPM` : "-- BPM";
  return `${provider} · ${beats} · ${bpm}`;
}
