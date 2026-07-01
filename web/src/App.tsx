import { useCallback, useEffect, useState } from "react";
import { RotateCcw } from "lucide-react";
import { clearHistory, getHistory, getJobResult, getJobStatus, updateBeats, uploadVideo } from "./api/client";
import { ProcessingPage } from "./pages/ProcessingPage";
import { PracticePage } from "./pages/PracticePage";
import { UploadPage } from "./pages/UploadPage";
import type { Beat, DanceResult, HistoryItem, JobPhase, JobStatus, MotionCueProvider } from "./types";

export function App() {
  const [phase, setPhase] = useState<JobPhase>("upload");
  const [jobId, setJobId] = useState<string | null>(null);
  const [status, setStatus] = useState<JobStatus | null>(null);
  const [result, setResult] = useState<DanceResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [initialBeatGroup, setInitialBeatGroup] = useState(4);
  const [motionCueProvider, setMotionCueProvider] = useState<MotionCueProvider>("llm");
  const [dancePrompt, setDancePrompt] = useState("");
  const [historyItems, setHistoryItems] = useState<HistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const refreshHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      setHistoryItems(await getHistory());
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "加载历史失败");
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  const poll = useCallback(async (id: string) => {
    const nextStatus = await getJobStatus(id);
    setStatus(nextStatus);

    if (nextStatus.status === "completed") {
      const nextResult = await getJobResult(id);
      setResult(nextResult);
      setPhase("practice");
    }

    if (nextStatus.status === "failed") {
      setError(nextStatus.message);
    }
  }, []);

  useEffect(() => {
    if (!jobId || phase !== "processing") {
      return undefined;
    }

    void poll(jobId);
    const interval = window.setInterval(() => {
      void poll(jobId);
    }, 1000);

    return () => window.clearInterval(interval);
  }, [jobId, phase, poll]);

  useEffect(() => {
    if (phase === "upload") {
      void refreshHistory();
    }
  }, [phase, refreshHistory]);

  async function handleUpload(file: File) {
    setUploading(true);
    setError(null);

    try {
      const response = await uploadVideo(file, {
        beatGroupSize: initialBeatGroup,
        motionCueProvider,
        dancePrompt,
      });
      setJobId(response.job_id);
      setPhase("processing");
      setStatus({
        job_id: response.job_id,
        status: "queued",
        progress: 0,
        message: "任务已提交",
        updated_at: Date.now() / 1000,
      });
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "上传失败");
    } finally {
      setUploading(false);
    }
  }

  async function handleSaveBeats(beats: Beat[], beatGroupSize: number) {
    if (!jobId) {
      return;
    }
    setError(null);
    await updateBeats(
      jobId,
      beats.map((beat) => beat.time),
      beatGroupSize,
    );
    setPhase("processing");
    setStatus({
      job_id: jobId,
      status: "queued",
      progress: 0,
      message: "正在按新节拍重新生成动作",
      updated_at: Date.now() / 1000,
    });
  }

  async function handleOpenHistory(item: HistoryItem) {
    setError(null);
    try {
      const nextResult = await getJobResult(item.job_id);
      setJobId(item.job_id);
      setResult(nextResult);
      setStatus(null);
      setPhase("practice");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "读取历史失败");
      void refreshHistory();
    }
  }

  async function handleClearHistory() {
    setError(null);
    try {
      await clearHistory();
      setHistoryItems([]);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "清理历史失败");
    }
  }

  function resetApp() {
    setPhase("upload");
    setJobId(null);
    setStatus(null);
    setResult(null);
    setError(null);
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Local MVP</p>
          <h1>Dance Decomposer</h1>
        </div>
        <button className="ghost-button" onClick={resetApp} title="重置" type="button">
          <RotateCcw size={18} />
        </button>
      </header>

      {error && <div className="error-banner">{error}</div>}

      {phase === "upload" && (
        <UploadPage
          beatGroupSize={initialBeatGroup}
          dancePrompt={dancePrompt}
          historyItems={historyItems}
          historyLoading={historyLoading}
          motionCueProvider={motionCueProvider}
          uploading={uploading}
          onClearHistory={handleClearHistory}
          onBeatGroupSizeChange={setInitialBeatGroup}
          onDancePromptChange={setDancePrompt}
          onOpenHistory={handleOpenHistory}
          onMotionCueProviderChange={setMotionCueProvider}
          onUpload={handleUpload}
        />
      )}

      {phase === "processing" && <ProcessingPage status={status} />}

      {phase === "practice" && result && <PracticePage result={result} onSaveBeats={handleSaveBeats} />}
    </main>
  );
}
