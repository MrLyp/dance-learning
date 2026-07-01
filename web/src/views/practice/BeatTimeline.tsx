import { useEffect, useMemo, useRef, useState } from "react";
import type { MouseEvent } from "react";
import type { Beat } from "../../types";
import { clamp, formatTime, groupBeats } from "../../utils/beat";

interface BeatTimelineProps {
  beats: Beat[];
  duration: number;
  currentTime: number;
  selectedIndex: number;
  selectedLoopIndices: number[];
  beatGroupSize: number;
  onBeatTimeChange: (index: number, time: number) => void;
  onFocus: (index: number) => void;
  onSelect: (index: number) => void;
  onSelectRange: (startIndex: number, endIndex: number) => void;
  onToggleLoop: (index: number) => void;
}

export function BeatTimeline({
  beats,
  duration,
  currentTime,
  selectedIndex,
  selectedLoopIndices,
  beatGroupSize,
  onBeatTimeChange,
  onFocus,
  onSelect,
  onSelectRange,
  onToggleLoop,
}: BeatTimelineProps) {
  const surfaceRef = useRef<HTMLDivElement | null>(null);
  const measureStripRef = useRef<HTMLDivElement | null>(null);
  const beatCardRefs = useRef<Record<number, HTMLDivElement | null>>({});
  const lastScrolledIndex = useRef<number | null>(null);
  const [draggingIndex, setDraggingIndex] = useState<number | null>(null);
  const groups = useMemo(() => groupBeats(beats, beatGroupSize), [beatGroupSize, beats]);
  const progress = clamp(currentTime / duration, 0, 1);

  useEffect(() => {
    if (lastScrolledIndex.current === selectedIndex) {
      return;
    }
    lastScrolledIndex.current = selectedIndex;
    const container = measureStripRef.current;
    const card = beatCardRefs.current[selectedIndex];
    if (!container || !card) {
      return;
    }

    const containerRect = container.getBoundingClientRect();
    const cardRect = card.getBoundingClientRect();
    const targetLeft =
      container.scrollLeft +
      cardRect.left -
      containerRect.left -
      container.clientWidth / 2 +
      card.clientWidth / 2;

    container.scrollTo({
      left: Math.max(0, targetLeft),
      behavior: "smooth",
    });
  }, [selectedIndex]);

  useEffect(() => {
    if (draggingIndex === null) {
      return undefined;
    }
    const activeIndex = draggingIndex;

    function handleMove(event: PointerEvent) {
      const surface = surfaceRef.current;
      if (!surface) {
        return;
      }
      const rect = surface.getBoundingClientRect();
      const ratio = clamp((event.clientX - rect.left) / rect.width, 0, 1);
      onBeatTimeChange(activeIndex, ratio * duration);
    }

    function handleUp() {
      setDraggingIndex(null);
    }

    window.addEventListener("pointermove", handleMove);
    window.addEventListener("pointerup", handleUp);
    return () => {
      window.removeEventListener("pointermove", handleMove);
      window.removeEventListener("pointerup", handleUp);
    };
  }, [draggingIndex, duration, onBeatTimeChange]);

  return (
    <div className="timeline-stack">
      <div className="song-progress-row">
        <span>播放进度</span>
        <div className="song-progress-track">
          <div className="song-progress-fill" style={{ width: `${progress * 100}%` }} />
        </div>
        <strong>
          {formatTime(currentTime)} / {formatTime(duration)}
        </strong>
      </div>

      <div className="measure-strip" ref={measureStripRef}>
        {groups.map((group) => {
          const groupIndices = group.beats.map((item) => item.index);
          const groupStartIndex = groupIndices[0] ?? 0;
          const groupEndIndex = groupIndices[groupIndices.length - 1] ?? groupStartIndex;
          const isGroupSelected = groupIndices.length > 0 && groupIndices.every((index) => selectedLoopIndices.includes(index));

          return (
            <section className={isGroupSelected ? "measure-group selected" : "measure-group"} key={group.measure}>
              <div className="measure-head">
                <div>
                  <strong>第 {group.measure} 组</strong>
                  <span>{group.beats.map((item) => item.beatNumber).join(" ")}</span>
                </div>
                <button
                  className="measure-select"
                  type="button"
                  onClick={() => {
                    onFocus(groupStartIndex);
                    onSelectRange(groupStartIndex, groupEndIndex);
                  }}
                >
                  {isGroupSelected ? "已选本组" : "选本组"}
                </button>
              </div>

              <div
                className="measure-beats"
                style={{ gridTemplateColumns: `repeat(${beatGroupSize}, minmax(74px, 1fr))` }}
              >
                {group.beats.map(({ beat, beatNumber, index }) => {
                  const isActive = index === selectedIndex;
                  const isSelected = selectedLoopIndices.includes(index);
                  const classes = [
                    "beat-cell",
                    isActive ? "active" : "",
                    isSelected ? "multi-selected" : "",
                    beatNumber === 1 ? "downbeat" : "",
                  ]
                    .filter(Boolean)
                    .join(" ");

                  return (
                    <div
                      className={classes}
                      key={`${beat.index}-${index}`}
                      ref={(node) => {
                        beatCardRefs.current[index] = node;
                      }}
                    >
                      <button
                        className="beat-card"
                        title={`播放 ${beat.label}`}
                        type="button"
                        onClick={(event: MouseEvent<HTMLButtonElement>) => {
                          if (event.shiftKey) {
                            onFocus(index);
                            onSelectRange(selectedIndex, index);
                            return;
                          }
                          if (event.metaKey || event.ctrlKey) {
                            onToggleLoop(index);
                            return;
                          }
                          onSelect(index);
                        }}
                      >
                        <span className="beat-number">{beatNumber}</span>
                        <span className="beat-label">{beat.label}</span>
                        <span className="beat-time">{formatTime(beat.time)}</span>
                      </button>
                      <button
                        className="select-toggle"
                        title={isSelected ? `取消选择 ${beat.label}` : `选择 ${beat.label}`}
                        type="button"
                        onClick={() => onToggleLoop(index)}
                      >
                        {isSelected ? "✓" : "+"}
                      </button>
                    </div>
                  );
                })}
              </div>
            </section>
          );
        })}
      </div>

      <div className="beat-ruler" ref={surfaceRef}>
        <div className="beat-ruler-fill" style={{ width: `${progress * 100}%` }} />
        {beats.map((beat, index) => {
          const left = `${clamp(beat.time / duration, 0, 1) * 100}%`;
          const isActive = index === selectedIndex;
          const isSelected = selectedLoopIndices.includes(index);
          return (
            <button
              className={["beat-handle", isActive ? "active" : "", isSelected ? "multi-selected" : ""]
                .filter(Boolean)
                .join(" ")}
              key={`${beat.index}-${index}`}
              style={{ left }}
              title={`拖动微调 ${beat.label}`}
              type="button"
              onPointerDown={(event) => {
                event.preventDefault();
                setDraggingIndex(index);
                onFocus(index);
              }}
            />
          );
        })}
      </div>
    </div>
  );
}
