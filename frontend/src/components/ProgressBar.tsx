import { useEffect, useRef } from "react";
import { openProgressSocket, ProgressEvent } from "../api";

interface Props {
  taskId: string;
  onDone: (text: string, segments: ProgressEvent["segments"]) => void;
  onError: (msg: string) => void;
}

export default function ProgressBar({ taskId, onDone, onError }: Props) {
  const progressRef = useRef<HTMLDivElement>(null);
  const labelRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    let lastPct = 0;
    let settled = false;

    const ws = openProgressSocket(
      taskId,
      (evt: ProgressEvent) => {
        const pct = evt.progress ?? lastPct;
        lastPct = pct;

        if (progressRef.current) {
          progressRef.current.style.width = `${pct}%`;
        }
        if (labelRef.current) {
          const label =
            evt.status === "done"
              ? "完成 ✓"
              : evt.status === "error"
              ? "错误"
              : evt.status === "queued"
              ? "排队中…"
              : `转写中 ${pct}%`;
          labelRef.current.textContent = label;
        }

        if (evt.status === "done") {
          settled = true;
          onDone(evt.text ?? "", evt.segments);
        } else if (evt.status === "error") {
          settled = true;
          onError(evt.error ?? "未知错误");
        }
      },
      () => {
        // If the WS closes after reaching 100% but we never got a "done" frame,
        // fetch the result directly so the user is never stuck.
        if (!settled && lastPct >= 100) {
          fetch(`/download/${taskId}?format=txt`)
            .then((r) => (r.ok ? r.text() : Promise.reject(r.status)))
            .then((text) => { settled = true; onDone(text, []); })
            .catch(() => { /* still nothing – just leave the bar at 100% */ });
        }
      }
    );

    return () => ws.close();
  }, [taskId, onDone, onError]);

  return (
    <div style={{ width: "100%", maxWidth: 480 }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          marginBottom: 6,
          fontSize: 13,
          color: "#aaa",
        }}
      >
        <span>转写进度</span>
        <span ref={labelRef}>排队中…</span>
      </div>
      <div
        style={{
          width: "100%",
          height: 8,
          background: "#2a2a38",
          borderRadius: 4,
          overflow: "hidden",
        }}
      >
        <div
          ref={progressRef}
          style={{
            height: "100%",
            width: "0%",
            background: "linear-gradient(90deg, #7c6fcd, #a78bfa)",
            borderRadius: 4,
            transition: "width 0.3s ease",
          }}
        />
      </div>
    </div>
  );
}
