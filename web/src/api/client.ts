import type { DanceResult, HistoryItem, JobStatus, MotionCueProvider } from "../types";

export const API_BASE = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000";

export function mediaUrl(path: string): string {
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${API_BASE}${path}`;
}

interface UploadVideoOptions {
  beatGroupSize: number;
  motionCueProvider: MotionCueProvider;
  dancePrompt: string;
}

export async function uploadVideo(file: File, options: UploadVideoOptions): Promise<{ job_id: string }> {
  const form = new FormData();
  form.append("file", file);
  form.append("beat_group_size", String(options.beatGroupSize));
  form.append("motion_cue_provider", options.motionCueProvider);
  form.append("dance_prompt", options.dancePrompt);

  const response = await fetch(`${API_BASE}/api/upload`, {
    method: "POST",
    body: form,
  });

  if (!response.ok) {
    throw new Error(await response.text());
  }

  return response.json();
}

export async function getJobStatus(jobId: string): Promise<JobStatus> {
  const response = await fetch(`${API_BASE}/api/jobs/${jobId}/status`);
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

export async function getJobResult(jobId: string): Promise<DanceResult> {
  const response = await fetch(`${API_BASE}/api/jobs/${jobId}/result`);
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

export async function getHistory(): Promise<HistoryItem[]> {
  const response = await fetch(`${API_BASE}/api/history`);
  if (!response.ok) {
    throw new Error(await response.text());
  }
  const payload = (await response.json()) as { items?: HistoryItem[] };
  return payload.items ?? [];
}

export async function clearHistory(): Promise<void> {
  const response = await fetch(`${API_BASE}/api/history`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error(await response.text());
  }
}

export async function updateBeats(jobId: string, beats: number[], beatGroupSize: number): Promise<void> {
  const response = await fetch(`${API_BASE}/api/jobs/${jobId}/beats`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ beats, beat_group_size: beatGroupSize }),
  });

  if (!response.ok) {
    throw new Error(await response.text());
  }
}
