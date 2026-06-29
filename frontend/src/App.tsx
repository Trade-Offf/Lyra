import { useState, useCallback } from "react";
import Uploader from "./components/Uploader";
import ProgressBar from "./components/ProgressBar";
import ResultView from "./components/ResultView";
import { Segment } from "./api";

type Phase = "idle" | "transcribing" | "done" | "error";

export default function App() {
  const [phase, setPhase] = useState<Phase>("idle");
  const [taskId, setTaskId] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [segments, setSegments] = useState<Segment[] | undefined>();
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const handleTaskReady = useCallback((id: string) => {
    setTaskId(id);
    setPhase("transcribing");
    setText("");
    setSegments(undefined);
    setErrMsg(null);
  }, []);

  const handleDone = useCallback((t: string, segs: Segment[] | undefined) => {
    setText(t);
    setSegments(segs);
    setPhase("done");
  }, []);

  const handleError = useCallback((msg: string) => {
    setErrMsg(msg);
    setPhase("error");
  }, []);

  function reset() {
    setPhase("idle");
    setTaskId(null);
    setText("");
    setSegments(undefined);
    setErrMsg(null);
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        padding: "48px 16px",
        gap: 32,
      }}
    >
      {/* Header */}
      <header style={{ textAlign: "center" }}>
        <h1 style={{ fontSize: 32, fontWeight: 700, letterSpacing: -1, marginBottom: 6 }}>
          Lyra 🎙
        </h1>
        <p style={{ color: "#888", fontSize: 15 }}>
          MLX-Whisper 本地音频转写 · 实时进度
        </p>
      </header>

      {/* Upload */}
      <Uploader onTaskReady={handleTaskReady} disabled={phase === "transcribing"} />

      {/* Progress */}
      {(phase === "transcribing") && taskId && (
        <ProgressBar taskId={taskId} onDone={handleDone} onError={handleError} />
      )}

      {/* Error */}
      {phase === "error" && (
        <div
          style={{
            maxWidth: 480,
            background: "#2d1818",
            border: "1px solid #6b2a2a",
            borderRadius: 12,
            padding: "16px 20px",
            color: "#ff8080",
            fontSize: 14,
            width: "100%",
          }}
        >
          <strong>转写失败：</strong> {errMsg}
          <button
            onClick={reset}
            style={{
              marginLeft: 16,
              padding: "4px 12px",
              borderRadius: 6,
              border: "none",
              background: "#6b2a2a",
              color: "#ffbaba",
              cursor: "pointer",
              fontSize: 13,
            }}
          >
            重试
          </button>
        </div>
      )}

      {/* Result */}
      {phase === "done" && taskId && (
        <>
          <ResultView taskId={taskId} text={text} segments={segments} />
          <button
            onClick={reset}
            style={{
              padding: "10px 28px",
              borderRadius: 10,
              border: "none",
              background: "#2a2a3a",
              color: "#bbb",
              cursor: "pointer",
              fontSize: 14,
            }}
          >
            转写新文件
          </button>
        </>
      )}
    </div>
  );
}
