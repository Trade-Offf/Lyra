const BASE = import.meta.env.VITE_API_BASE ?? "";

export interface UploadResult {
  file_id: string;
  filename: string;
}

export interface TranscribeResult {
  task_id: string;
  status: string;
}

export interface ProgressEvent {
  status: "queued" | "running" | "done" | "error";
  progress: number;
  text?: string;
  segments?: Segment[];
  error?: string;
}

export interface Segment {
  start: number;
  end: number;
  text: string;
}

export async function uploadAudio(file: File): Promise<UploadResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/upload`, { method: "POST", body: form });
  if (!res.ok) throw new Error(`Upload failed: ${res.status} ${await res.text()}`);
  return res.json();
}

export async function startTranscribe(fileId: string): Promise<TranscribeResult> {
  const res = await fetch(`${BASE}/transcribe/${fileId}`, { method: "POST" });
  if (!res.ok) throw new Error(`Transcribe failed: ${res.status} ${await res.text()}`);
  return res.json();
}

export function openProgressSocket(
  taskId: string,
  onEvent: (evt: ProgressEvent) => void,
  onClose?: () => void
): WebSocket {
  const wsBase = BASE.replace(/^http/, "ws") || `ws://${location.host}`;
  const ws = new WebSocket(`${wsBase}/progress/${taskId}`);
  ws.onmessage = (e) => {
    try {
      onEvent(JSON.parse(e.data) as ProgressEvent);
    } catch {
      // ignore parse errors
    }
  };
  ws.onclose = () => onClose?.();
  return ws;
}

export function downloadUrl(taskId: string, format: "txt" | "srt"): string {
  return `${BASE}/download/${taskId}?format=${format}`;
}
