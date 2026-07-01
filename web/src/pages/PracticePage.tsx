import { useEffect, useMemo, useRef, useState } from "react";
import { Save } from "lucide-react";
import { mediaUrl } from "../api/client";
import type { Beat, DanceResult } from "../types";
import { BeatTimeline } from "../views/practice/BeatTimeline";
import { PracticeVideoView } from "../views/practice/PracticeVideoView";
import { StepPanel } from "../views/practice/StepPanel";
import {
  clamp,
  clampIndex,
  findCurrentBeat,
  getBeatSegment,
  getLoopRange,
  relabelBeats,
  sortedUnique,
} from "../utils/beat";

type PlaybackMode = "free" | "single" | "loop";

interface PracticePageProps {
  result: DanceResult;
  onSaveBeats: (beats: Beat[], beatGroupSize: number) => Promise<void>;
}

export function PracticePage({ result, onSaveBeats }: PracticePageProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const videoPanelRef = useRef<HTMLDivElement | null>(null);
  const singlePlaybackSettleRef = useRef<{ index: number; time: number } | null>(null);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [currentTime, setCurrentTime] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [playbackRate, setPlaybackRate] = useState(0.75);
  const [mirrored, setMirrored] = useState(false);
  const [beatGroupSize, setBeatGroupSize] = useState(result.beat_group_size);
  const [beats, setBeats] = useState<Beat[]>(result.beats);
  const [playMode, setPlayMode] = useState<PlaybackMode>("free");
  const [loopSelection, setLoopSelection] = useState<number[]>([]);
  const [videoPanelHeight, setVideoPanelHeight] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const duration = Math.max(result.video.duration || 0, ...beats.map((beat) => beat.time), 1);
  const selectedLoopIndices = useMemo(() => sortedUnique(loopSelection, beats.length), [beats.length, loopSelection]);
  const loopRange = useMemo(
    () => getLoopRange(beats, duration, selectedLoopIndices.length ? selectedLoopIndices : [selectedIndex]),
    [beats, duration, selectedIndex, selectedLoopIndices],
  );

  useEffect(() => {
    setBeats(result.beats);
    setBeatGroupSize(result.beat_group_size);
    setSelectedIndex(0);
    setCurrentTime(0);
    setPlayMode("free");
    setLoopSelection([]);
    singlePlaybackSettleRef.current = null;
  }, [result]);

  useEffect(() => {
    if (videoRef.current) {
      videoRef.current.playbackRate = playbackRate;
    }
  }, [playbackRate]);

  useEffect(() => {
    const panel = videoPanelRef.current;
    if (!panel) {
      return undefined;
    }

    const updateHeight = () => setVideoPanelHeight(Math.round(panel.getBoundingClientRect().height));
    updateHeight();

    if (typeof ResizeObserver === "undefined") {
      window.addEventListener("resize", updateHeight);
      return () => window.removeEventListener("resize", updateHeight);
    }

    const observer = new ResizeObserver(updateHeight);
    observer.observe(panel);
    return () => observer.disconnect();
  }, []);

  const selectedStep = result.steps[selectedIndex] ?? result.steps[0];
  const selectedSegment = getBeatSegment(beats, duration, selectedIndex);
  const currentBeat =
    selectedSegment && currentTime >= selectedSegment.start - 0.03 && currentTime < selectedSegment.end + 0.03
      ? beats[selectedIndex]
      : null;

  function focusBeat(index: number) {
    const targetIndex = clampIndex(index, beats.length);
    const beat = beats[targetIndex];
    if (!beat) {
      return;
    }
    setSelectedIndex(targetIndex);
    setCurrentTime(beat.time);
    singlePlaybackSettleRef.current = null;
    if (videoRef.current) {
      videoRef.current.currentTime = beat.time;
    }
  }

  function playBeat(index: number, settleOnBeat = false) {
    const targetIndex = clampIndex(index, beats.length);
    const beat = beats[targetIndex];
    const segment = getBeatSegment(beats, duration, targetIndex);
    const player = videoRef.current;
    if (!beat || !segment || !player) {
      return;
    }
    singlePlaybackSettleRef.current = settleOnBeat ? { index: targetIndex, time: beat.time } : null;
    setPlayMode("single");
    setSelectedIndex(targetIndex);
    setCurrentTime(segment.start);
    player.currentTime = segment.start;
    void player.play();
  }

  function playLoop() {
    const targets = selectedLoopIndices.length ? selectedLoopIndices : [selectedIndex];
    const nextRange = getLoopRange(beats, duration, targets);
    const player = videoRef.current;
    if (!player || !nextRange) {
      return;
    }
    singlePlaybackSettleRef.current = null;
    setLoopSelection(targets);
    setPlayMode("loop");
    setSelectedIndex(nextRange.startIndex);
    setCurrentTime(nextRange.start);
    player.currentTime = nextRange.start;
    void player.play();
  }

  function toggleLoopBeat(index: number) {
    setLoopSelection((current) =>
      current.includes(index)
        ? current.filter((item) => item !== index)
        : sortedUnique([...current, index], beats.length),
    );
  }

  function selectLoopRange(startIndex: number, endIndex: number) {
    if (!beats.length) {
      return;
    }
    const start = clampIndex(Math.min(startIndex, endIndex), beats.length);
    const end = clampIndex(Math.max(startIndex, endIndex), beats.length);
    setLoopSelection(Array.from({ length: end - start + 1 }, (_, offset) => start + offset));
  }

  function selectForwardBeats(count: number) {
    if (!beats.length) {
      return;
    }
    const start = clampIndex(selectedIndex, beats.length);
    const end = clampIndex(start + count - 1, beats.length);
    selectLoopRange(start, end);
  }

  function selectNextLoopGroup() {
    if (!beats.length) {
      return;
    }
    const groupSize = selectedLoopIndices.length || beatGroupSize;
    const currentEnd = selectedLoopIndices.length ? selectedLoopIndices[selectedLoopIndices.length - 1] : selectedIndex;
    const nextStart = clampIndex(currentEnd + 1, beats.length);
    const nextEnd = clampIndex(nextStart + groupSize - 1, beats.length);
    setSelectedIndex(nextStart);
    setCurrentTime(beats[nextStart]?.time ?? currentTime);
    if (videoRef.current && beats[nextStart]) {
      videoRef.current.currentTime = beats[nextStart].time;
    }
    selectLoopRange(nextStart, nextEnd);
  }

  function shiftSelected(delta: number) {
    setBeats((current) =>
      current.map((beat, index) =>
        index === selectedIndex
          ? { ...beat, time: clamp(Number((beat.time + delta).toFixed(3)), 0, duration) }
          : beat,
      ),
    );
  }

  function updateBeatTime(index: number, time: number) {
    setBeats((current) =>
      current.map((beat, beatIndex) =>
        beatIndex === index ? { ...beat, time: clamp(Number(time.toFixed(3)), 0, duration) } : beat,
      ),
    );
  }

  async function saveBeats() {
    setSaving(true);
    try {
      await onSaveBeats(
        relabelBeats(
          [...beats].sort((left, right) => left.time - right.time),
          beatGroupSize,
        ),
        beatGroupSize,
      );
    } finally {
      setSaving(false);
    }
  }

  function handleTimeUpdate(player: HTMLVideoElement) {
    const nextTime = player.currentTime;
    setCurrentTime(nextTime);

    if (playMode === "single") {
      const segment = getBeatSegment(beats, duration, selectedIndex);
      const endTime = segment?.end ?? duration;
      if (nextTime >= endTime - 0.035) {
        const settleTime =
          singlePlaybackSettleRef.current?.index === selectedIndex
            ? clamp(singlePlaybackSettleRef.current.time, segment?.start ?? 0, endTime)
            : endTime;
        singlePlaybackSettleRef.current = null;
        player.pause();
        player.currentTime = settleTime;
        setCurrentTime(settleTime);
        setPlayMode("free");
        return;
      }
    }

    if (playMode === "loop" && selectedLoopIndices.length) {
      if (!loopRange) {
        setPlayMode("free");
        return;
      }

      if (nextTime < loopRange.start - 0.05 || nextTime >= loopRange.end - 0.035) {
        player.currentTime = loopRange.start;
        setCurrentTime(loopRange.start);
        setSelectedIndex(loopRange.startIndex);
        if (player.paused) {
          void player.play();
        }
        return;
      }

      const nextBeatIndex = findCurrentBeat(beats, nextTime, duration);
      const nextIndex = nextBeatIndex >= 0 ? clamp(nextBeatIndex, loopRange.startIndex, loopRange.endIndex) : loopRange.startIndex;
      if (nextBeatIndex >= 0 && nextIndex !== selectedIndex) {
        setSelectedIndex(nextIndex);
      }
      return;
    }

    const nextIndex = findCurrentBeat(beats, nextTime, duration);
    if (nextIndex >= 0 && nextIndex !== selectedIndex) {
      setSelectedIndex(nextIndex);
    }
  }

  function togglePlay() {
    const player = videoRef.current;
    if (!player) {
      return;
    }
    if (player.paused) {
      singlePlaybackSettleRef.current = null;
      setPlayMode("free");
      void player.play();
    } else {
      player.pause();
    }
  }

  function handleEnded() {
    if (playMode === "loop" && loopRange && videoRef.current) {
      videoRef.current.currentTime = loopRange.start;
      setCurrentTime(loopRange.start);
      setSelectedIndex(loopRange.startIndex);
      void videoRef.current.play();
      return;
    }
    setIsPlaying(false);
    setPlayMode("free");
    singlePlaybackSettleRef.current = null;
  }

  return (
    <section className="practice-layout">
      <PracticeVideoView
        videoRef={videoRef}
        videoPanelRef={videoPanelRef}
        sourceUrl={mediaUrl(result.source_video_url)}
        mirrored={mirrored}
        isPlaying={isPlaying}
        playbackRate={playbackRate}
        playMode={playMode}
        loopCount={selectedLoopIndices.length || 1}
        currentBeatLabel={currentBeat?.label ?? null}
        onPause={() => setIsPlaying(false)}
        onPlay={() => setIsPlaying(true)}
        onEnded={handleEnded}
        onTimeUpdate={handleTimeUpdate}
        onTogglePlay={togglePlay}
        onPreviousBeat={() => playBeat(Math.max(0, selectedIndex - 1))}
        onNextBeat={() => playBeat(Math.min(beats.length - 1, selectedIndex + 1))}
        onPlaybackRateChange={setPlaybackRate}
        onToggleMirror={() => setMirrored((value) => !value)}
        onPlayLoop={playLoop}
      />

      <StepPanel step={selectedStep} bpm={result.bpm} panelHeight={videoPanelHeight} />

      <div className="timeline-panel">
        <div className="timeline-toolbar">
          <div className="segmented compact">
            {[4, 8].map((value) => (
              <button
                className={beatGroupSize === value ? "active" : ""}
                key={value}
                onClick={() => {
                  setBeatGroupSize(value);
                  setBeats((current) => relabelBeats(current, value));
                }}
                type="button"
              >
                {value} 拍
              </button>
            ))}
          </div>

          <div className="nudge-row">
            <button className="text-button" type="button" onClick={() => shiftSelected(-0.05)}>
              -0.05s
            </button>
            <span>
              {beats[selectedIndex]?.label ?? "--"} · {beats[selectedIndex]?.time.toFixed(2) ?? "0.00"}s
            </span>
            <button className="text-button" type="button" onClick={() => shiftSelected(0.05)}>
              +0.05s
            </button>
          </div>

          <div className="selection-actions">
            <span>已选 {selectedLoopIndices.length} 拍</span>
            <button className="text-button" type="button" onClick={() => selectForwardBeats(4)}>
              选 4 拍
            </button>
            <button className="text-button" type="button" onClick={() => selectForwardBeats(8)}>
              选 8 拍
            </button>
            <button className="text-button" type="button" onClick={() => selectForwardBeats(16)}>
              选 16 拍
            </button>
            <button className="text-button" type="button" onClick={selectNextLoopGroup}>
              下一组
            </button>
            <button
              className="text-button"
              disabled={!selectedLoopIndices.length}
              type="button"
              onClick={() => {
                setLoopSelection([]);
                if (playMode === "loop") {
                  setPlayMode("free");
                }
              }}
            >
              清空
            </button>
          </div>

          <button className="primary-button slim" disabled={saving} type="button" onClick={saveBeats}>
            <Save size={17} />
            {saving ? "保存中" : "保存节拍"}
          </button>
        </div>

        <BeatTimeline
          beats={beats}
          duration={duration}
          currentTime={currentTime}
          selectedIndex={selectedIndex}
          selectedLoopIndices={selectedLoopIndices}
          beatGroupSize={beatGroupSize}
          onBeatTimeChange={updateBeatTime}
          onFocus={focusBeat}
          onSelect={(index) => playBeat(index, true)}
          onSelectRange={selectLoopRange}
          onToggleLoop={toggleLoopBeat}
        />
      </div>
    </section>
  );
}
