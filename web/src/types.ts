export type JobPhase = "upload" | "processing" | "practice";
export type MotionCueProvider = "rules" | "llm";

export interface JobStatus {
  job_id: string;
  status: "queued" | "processing" | "completed" | "failed";
  progress: number;
  message: string;
  updated_at: number;
  result_url?: string;
}

export interface HistoryItem {
  job_id: string;
  updated_at: number;
  result_url: string;
  bpm?: number;
  beat_group_size?: number;
  step_count?: number;
  duration?: number;
  motion_cue_provider?: string;
  dance_prompt?: string;
}

export interface Beat {
  index: number;
  label: string;
  time: number;
  start_time?: number;
  end_time?: number;
  duration?: number;
}

export interface PosePoint {
  x: number;
  y: number;
  z: number;
  visibility: number;
}

export interface MotionCue {
  from_label: string | null;
  to_label: string;
  summary: string;
  head: string;
  body: string;
  arms: string;
  legs: string;
  footwork: string;
  confidence: number;
  generator: string;
}

export interface Step {
  index: number;
  label: string;
  beat_time?: number;
  start_time: number;
  end_time: number;
  frame_url: string;
  overlay_url: string;
  pose: {
    available: boolean;
    pose_landmarks: PosePoint[];
    normalized_pose: PosePoint[];
    joint_angles: Record<string, number>;
    hand_landmarks: {
      left: PosePoint[];
      right: PosePoint[];
    };
    face_landmarks: PosePoint[];
  };
  transition?: MotionCue;
}

export interface DanceResult {
  job_id: string;
  source_video_url: string;
  video: {
    fps: number;
    frame_count: number;
    width: number;
    height: number;
    duration: number;
  };
  bpm: number;
  beat_group_size: number;
  beat_analysis?: {
    source: string;
    raw_beat_count: number;
    generated_beat_count: number;
    beat_interval: number;
    detected_start_time?: number;
    detected_end_time?: number;
    motion_cue_provider?: string;
    dance_prompt?: string;
  };
  beats: Beat[];
  steps: Step[];
}
