import { useState } from "react";
import { downloadUrl, Segment } from "../api";

interface Props {
  taskId: string;
  text: string;
  segments: Segment[] | undefined;
}

export default function ResultView({ taskId, text, segments }: Props) {
  const [copied, setCopied] = useState(false);

  function copy() {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  }

  return (
    <div
      style={{
        width: "100%",
        maxWidth: 700,
        background: "#16161f",
        borderRadius: 16,
        padding: 24,
        display: "flex",
        flexDirection: "column",
        gap: 16,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h2 style={{ fontSize: 18, fontWeight: 600 }}>转写结果</h2>
        <div style={{ display: "flex", gap: 8 }}>
          <button onClick={copy} style={btnStyle("#3a3a4a")}>
            {copied ? "已复制 ✓" : "复制"}
          </button>
          <a href={downloadUrl(taskId, "txt")} download style={linkBtnStyle("#5046a0")}>
            下载 TXT
          </a>
          <a href={downloadUrl(taskId, "srt")} download style={linkBtnStyle("#3b6ea5")}>
            下载 SRT
          </a>
        </div>
      </div>

      {/* Full transcript */}
      <pre
        style={{
          whiteSpace: "pre-wrap",
          wordBreak: "break-word",
          fontSize: 15,
          lineHeight: 1.7,
          color: "#ddd",
          background: "#0f0f17",
          borderRadius: 10,
          padding: 16,
          maxHeight: 320,
          overflowY: "auto",
        }}
      >
        {text || <span style={{ color: "#555" }}>（无文本）</span>}
      </pre>

      {/* Segment timeline */}
      {segments && segments.length > 0 && (
        <details>
          <summary style={{ cursor: "pointer", color: "#888", fontSize: 13, userSelect: "none" }}>
            分段时间轴 ({segments.length} 段)
          </summary>
          <div
            style={{
              marginTop: 10,
              display: "flex",
              flexDirection: "column",
              gap: 6,
              maxHeight: 280,
              overflowY: "auto",
            }}
          >
            {segments.map((seg, i) => (
              <div
                key={i}
                style={{
                  display: "grid",
                  gridTemplateColumns: "110px 1fr",
                  gap: 8,
                  fontSize: 13,
                  padding: "6px 8px",
                  borderRadius: 6,
                  background: "#1c1c28",
                }}
              >
                <span style={{ color: "#666", fontVariantNumeric: "tabular-nums" }}>
                  {fmt(seg.start)} → {fmt(seg.end)}
                </span>
                <span>{seg.text}</span>
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}

function fmt(s: number): string {
  const m = Math.floor(s / 60);
  const sec = (s % 60).toFixed(1).padStart(4, "0");
  return `${m}:${sec}`;
}

function btnStyle(bg: string): React.CSSProperties {
  return {
    padding: "6px 14px",
    borderRadius: 8,
    border: "none",
    background: bg,
    color: "#ddd",
    cursor: "pointer",
    fontSize: 13,
    fontWeight: 500,
  };
}

function linkBtnStyle(bg: string): React.CSSProperties {
  return {
    ...btnStyle(bg),
    textDecoration: "none",
    display: "inline-block",
    lineHeight: "normal",
  };
}
