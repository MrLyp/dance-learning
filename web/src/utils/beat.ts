import type { Beat } from "../types";

export interface BeatGroup {
  measure: number;
  beats: Array<{ beat: Beat; index: number; beatNumber: number }>;
}

export interface BeatSegment {
  beat: number;
  start: number;
  end: number;
}

export interface LoopRange {
  start: number;
  end: number;
  startIndex: number;
  endIndex: number;
}

export function relabelBeats(beats: Beat[], groupSize: number): Beat[] {
  return beats.map((beat, index) => ({
    ...beat,
    index: index + 1,
    label: `${Math.floor(index / groupSize) + 1}-${(index % groupSize) + 1}`,
  }));
}

export function groupBeats(beats: Beat[], groupSize: number): BeatGroup[] {
  const groups: BeatGroup[] = [];
  beats.forEach((beat, index) => {
    const measure = Math.floor(index / groupSize) + 1;
    const beatNumber = (index % groupSize) + 1;
    if (!groups[measure - 1]) {
      groups[measure - 1] = { measure, beats: [] };
    }
    groups[measure - 1].beats.push({ beat, index, beatNumber });
  });
  return groups;
}

export function sortedUnique(indices: number[], maxExclusive: number): number[] {
  return Array.from(new Set(indices.filter((index) => index >= 0 && index < maxExclusive))).sort((left, right) => left - right);
}

export function getLoopRange(beats: Beat[], duration: number, indices: number[]): LoopRange | null {
  const targets = sortedUnique(indices, beats.length);
  if (!targets.length) {
    return null;
  }

  const startIndex = targets[0];
  const endIndex = targets[targets.length - 1];
  const startSegment = getBeatSegment(beats, duration, startIndex);
  const endSegment = getBeatSegment(beats, duration, endIndex);
  const start = startSegment?.start ?? 0;
  const end = endSegment?.end ?? duration;

  if (end <= start) {
    return null;
  }

  return { start, end, startIndex, endIndex };
}

export function clampIndex(index: number, length: number): number {
  if (length <= 0) {
    return 0;
  }
  return Math.max(0, Math.min(length - 1, index));
}

export function getBeatSegment(beats: Beat[], duration: number, index: number): BeatSegment | null {
  const beat = beats[index];
  if (!beat) {
    return null;
  }

  if (typeof beat.start_time === "number" && typeof beat.end_time === "number" && beat.end_time > beat.start_time) {
    return {
      beat: beat.time,
      start: clamp(beat.start_time, 0, duration),
      end: clamp(beat.end_time, 0, duration),
    };
  }

  const previousBeat = beats[index - 1]?.time;
  const nextBeat = beats[index + 1]?.time;
  const previousGap = typeof previousBeat === "number" ? beat.time - previousBeat : undefined;
  const nextGap = typeof nextBeat === "number" ? nextBeat - beat.time : previousGap;
  const safeGap = nextGap && nextGap > 0 ? nextGap : 0.5;
  const start =
    typeof previousBeat === "number"
      ? (previousBeat + beat.time) / 2
      : Math.max(0, beat.time - safeGap / 2);
  const end =
    typeof nextBeat === "number"
      ? (beat.time + nextBeat) / 2
      : Math.min(duration, beat.time + safeGap / 2);

  return {
    beat: beat.time,
    start: clamp(start, 0, duration),
    end: Math.max(clamp(start, 0, duration), clamp(end, 0, duration)),
  };
}

export function findCurrentBeat(beats: Beat[], currentTime: number, duration = Number.POSITIVE_INFINITY): number {
  let selected = -1;
  for (let index = 0; index < beats.length; index += 1) {
    const segment = getBeatSegment(beats, duration, index);
    if (!segment) {
      continue;
    }
    if (currentTime >= segment.start - 0.03 && currentTime < segment.end - 0.03) {
      return index;
    }
    if (currentTime >= segment.start) {
      selected = index;
    }
  }
  return selected;
}

export function formatTime(seconds: number): string {
  const safeSeconds = Math.max(0, seconds);
  const minutes = Math.floor(safeSeconds / 60);
  const remaining = Math.floor(safeSeconds % 60);
  const decimal = Math.floor((safeSeconds % 1) * 10);
  return `${minutes}:${remaining.toString().padStart(2, "0")}.${decimal}`;
}

export function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

