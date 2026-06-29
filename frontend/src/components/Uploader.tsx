import { useRef, useState, DragEvent, ChangeEvent } from "react";
import { uploadAudio, startTranscribe } from "../api";

interface Props {
  onTaskReady: (taskId: string) => void;
  disabled?: boolean;
}

const ACCEPTED = ".wav,.mp3,.m4a,.flac,.ogg,.webm,.mp4";

export default function Uploader({ onTaskReady, disabled }: Props) {
  const [dragging, setDragging] = useState(false);
  const [status, setStatus] = useState<"idle" | "uploading" | "starting">("idle");
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  async function handle(file: File) {
    setError(null);
    try {
      setStatus("uploading");
      const { file_id } = await uploadAudio(file);
      setStatus("starting");
      const { task_id } = await startTranscribe(file_id);
      onTaskReady(task_id);
    } catch (e) {
      setError(String(e));
    } finally {
      setStatus("idle");
    }
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handle(file);
  }

  function onChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) handle(file);
  }

  const busy = status !== "idle" || disabled;

  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 16 }}>
      <div
        onClick={() => !busy && inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        style={{
          width: "100%",
          maxWidth: 480,
          border: `2px dashed ${dragging ? "#7c6fcd" : "#3a3a4a"}`,
          borderRadius: 16,
          padding: "48px 24px",
          textAlign: "center",
          cursor: busy ? "not-allowed" : "pointer",
          background: dragging ? "#1e1b2e" : "#16161f",
          transition: "all 0.2s",
          opacity: busy ? 0.6 : 1,
        }}
      >
        <div style={{ fontSize: 40, marginBottom: 12 }}>🎙</div>
        {status === "uploading" && <p>上传中…</p>}
        {status === "starting" && <p>启动转写…</p>}
        {status === "idle" && (
          <>
            <p style={{ fontWeight: 600, fontSize: 16 }}>拖拽音频文件到此处</p>
            <p style={{ color: "#888", fontSize: 14, marginTop: 6 }}>
              或点击选择 · 支持 WAV / MP3 / M4A / FLAC / OGG / WebM / MP4
            </p>
          </>
        )}
      </div>
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED}
        style={{ display: "none" }}
        onChange={onChange}
      />
      {error && (
        <p style={{ color: "#ff6b6b", fontSize: 14 }}>{error}</p>
      )}
    </div>
  );
}
