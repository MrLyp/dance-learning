import { useEffect, useState, type RefObject } from "react";
import { ChevronLeft, ChevronRight, Expand, FlipHorizontal, Gauge, Minimize, Pause, Play, RotateCcw } from "lucide-react";

type PlaybackMode = "free" | "single" | "loop";

interface PracticeVideoViewProps {
  videoRef: RefObject<HTMLVideoElement>;
  videoPanelRef: RefObject<HTMLDivElement>;
  sourceUrl: string;
  mirrored: boolean;
  isPlaying: boolean;
  playbackRate: number;
  playMode: PlaybackMode;
  loopCount: number;
  currentBeatLabel: string | null;
  onPause: () => void;
  onPlay: () => void;
  onEnded: () => void;
  onTimeUpdate: (player: HTMLVideoElement) => void;
  onTogglePlay: () => void;
  onPreviousBeat: () => void;
  onNextBeat: () => void;
  onPlaybackRateChange: (value: number) => void;
  onToggleMirror: () => void;
  onPlayLoop: () => void;
}

export function PracticeVideoView({
  videoRef,
  videoPanelRef,
  sourceUrl,
  mirrored,
  isPlaying,
  playbackRate,
  playMode,
  loopCount,
  currentBeatLabel,
  onPause,
  onPlay,
  onEnded,
  onTimeUpdate,
  onTogglePlay,
  onPreviousBeat,
  onNextBeat,
  onPlaybackRateChange,
  onToggleMirror,
  onPlayLoop,
}: PracticeVideoViewProps) {
  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    function syncFullscreenState() {
      const shell = videoPanelRef.current?.querySelector<HTMLElement>(".video-fullscreen-shell");
      setIsFullscreen(Boolean(shell && document.fullscreenElement === shell));
    }

    syncFullscreenState();
    document.addEventListener("fullscreenchange", syncFullscreenState);
    return () => document.removeEventListener("fullscreenchange", syncFullscreenState);
  }, [videoPanelRef]);

  async function toggleFullscreen() {
    const shell = videoPanelRef.current?.querySelector<HTMLElement>(".video-fullscreen-shell");
    if (!shell) {
      return;
    }

    if (document.fullscreenElement === shell) {
      await document.exitFullscreen();
      return;
    }

    if (!shell.requestFullscreen) {
      return;
    }
    await shell.requestFullscreen();
  }

  return (
    <div className="video-panel" ref={videoPanelRef}>
      <div className="video-fullscreen-shell">
        <div className="video-stage">
          <video
            ref={videoRef}
            className={mirrored ? "mirrored" : ""}
            src={sourceUrl}
            onPause={onPause}
            onPlay={onPlay}
            onEnded={onEnded}
            onTimeUpdate={(event) => onTimeUpdate(event.currentTarget)}
          />
          <div className="beat-overlay" aria-live="polite">
            <span>当前节拍</span>
            <strong>{currentBeatLabel ?? "--"}</strong>
          </div>
        </div>

        <div className="control-row">
          <button className="icon-button" title="上一拍" type="button" onClick={onPreviousBeat}>
            <ChevronLeft size={18} />
          </button>
          <button className="icon-button" title={isPlaying ? "暂停" : "播放"} type="button" onClick={onTogglePlay}>
            {isPlaying ? <Pause size={18} /> : <Play size={18} />}
          </button>
          <button className="icon-button" title="下一拍" type="button" onClick={onNextBeat}>
            <ChevronRight size={18} />
          </button>
          <label className="inline-field">
            <Gauge size={16} />
            <select value={playbackRate} onChange={(event) => onPlaybackRateChange(Number(event.target.value))}>
              <option value={0.5}>0.5x</option>
              <option value={0.75}>0.75x</option>
              <option value={1}>1x</option>
            </select>
          </label>
          <button className={mirrored ? "text-button active" : "text-button"} type="button" onClick={onToggleMirror}>
            <FlipHorizontal size={17} />
            镜像
          </button>
          <button className="text-button" type="button" onClick={() => void toggleFullscreen()}>
            {isFullscreen ? <Minimize size={17} /> : <Expand size={17} />}
            {isFullscreen ? "退出全屏" : "全屏"}
          </button>
          <button className={playMode === "loop" ? "text-button active" : "text-button"} type="button" onClick={onPlayLoop}>
            <RotateCcw size={17} />
            循环 {loopCount || 1} 拍
          </button>
        </div>
      </div>
    </div>
  );
}
