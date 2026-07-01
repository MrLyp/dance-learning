import type { JobStatus } from "../types";

interface ProcessingPageProps {
  status: JobStatus | null;
}

export function ProcessingPage({ status }: ProcessingPageProps) {
  const progress = Math.round((status?.progress ?? 0) * 100);

  return (
    <section className="processing-panel">
      <div className="progress-ring">{progress}%</div>
      <div className="progress-copy">
        <h2>{status?.message ?? "准备处理"}</h2>
        <div className="progress-track">
          <div className="progress-fill" style={{ width: `${progress}%` }} />
        </div>
      </div>
    </section>
  );
}

