# Lyra — MLX-Whisper 转写平台

本地运行，完全离线，使用 Apple MLX 加速（M 系列芯片）。

## 快速开始

### 1. 环境要求

- macOS（Apple Silicon，MLX 需要 Metal GPU）
- Python 3.11（已有 `.venv`）
- Node.js ≥ 18（前端，可选）

### 2. 预下载模型（首次必做，否则进度条会卡在 0%）

> **为什么需要手动下载？**
> 默认模型 `whisper-large-v3-turbo` 约 **800 MB**。如果跳过此步骤直接启动，
> 模型会在第一次转写请求时在后台静默下载，这期间进度条停在 0% 且无任何提示，
> 看起来像卡死，实际是在等网络。**强烈建议先跑完下面的命令再启动服务。**

```bash
cd lyra
source .venv/bin/activate

# 下载 whisper-large-v3-turbo（约 800 MB，带进度条，支持断点续传）
python -c "
from huggingface_hub import snapshot_download
snapshot_download('mlx-community/whisper-large-v3-turbo')
print('模型下载完成，可以启动服务了。')
"
```

下载期间会看到如下进度，完成后再启动：

```
Fetching 4 files: 100%|██████████| 4/4 [xx:xx<00:00]
模型下载完成，可以启动服务了。
```

> **换小模型（可选）**：如果网络慢或只想快速验证功能，可改用 `whisper-tiny`（约 75 MB）：
> ```bash
> python -c "from huggingface_hub import snapshot_download; snapshot_download('mlx-community/whisper-tiny')"
> MODEL_NAME=mlx-community/whisper-tiny ./start.sh
> ```

### 3. 启动

```bash
cd lyra
./start.sh          # 同时启动后端 + 前端
./start.sh --no-frontend   # 仅后端
```

| 服务     | 地址                          |
|----------|-------------------------------|
| 后端 API | http://localhost:8000         |
| API 文档 | http://localhost:8000/docs    |
| 前端     | http://localhost:5173         |

日志：`.logs/backend.log` / `.logs/frontend.log`

### 3. 手动启动（调试）

```bash
source .venv/bin/activate
PYTHONPATH=. uvicorn backend.main:app --reload --port 8000
```

```bash
cd frontend && npm install && npm run dev
```

---

## API 速查

### POST /upload
上传音频文件。

```bash
curl -F "file=@sample.wav" http://localhost:8000/upload
# {"file_id": "abc123...", "filename": "sample.wav"}
```

### POST /transcribe/{file_id}
启动异步转写，立即返回 `task_id`（HTTP 202）。

```bash
curl -X POST http://localhost:8000/transcribe/abc123...
# {"task_id": "xyz...", "status": "queued"}
```

### WS /progress/{task_id}
实时进度推送（WebSocket）。

```bash
# 使用 websocat
websocat ws://localhost:8000/progress/xyz...
```

事件格式：
```json
{"status": "running", "progress": 42}
{"status": "done",    "progress": 100, "text": "...", "segments": [...]}
{"status": "error",   "error": "..."}
```

### GET /download/{task_id}?format=txt|srt
下载转写结果。

```bash
curl "http://localhost:8000/download/xyz...?format=srt" -o output.srt
```

---

## 环境变量

| 变量             | 默认值                                    | 说明                           |
|------------------|-------------------------------------------|--------------------------------|
| `MODEL_NAME`     | `mlx-community/whisper-large-v3-turbo`    | MLX Whisper 模型（首次自动下载）|
| `CORS_ORIGINS`   | `http://localhost:5173,http://localhost:3000` | 允许的前端来源             |
| `MAX_UPLOAD_SIZE`| `524288000`（500 MB）                     | 最大上传大小（字节）           |

---

## 目录结构

```
lyra/
├── backend/
│   ├── main.py              # FastAPI 入口
│   ├── config.py            # 配置（读环境变量）
│   ├── task_manager.py      # 内存任务注册表 + asyncio.Queue
│   ├── asr/
│   │   ├── engine.py        # MLX-Whisper 推理封装（Phase 0）
│   │   ├── steady_gate.py   # 稳态门控接口（Phase 2 占位）
│   │   ├── chunk_solver.py  # 并行块解码接口（Phase 3 占位）
│   │   └── benchmark.py     # RTF / WER 测量框架
│   ├── api/
│   │   ├── routes.py        # HTTP 路由
│   │   └── progress.py      # WebSocket 进度推送
│   ├── utils/
│   │   └── formats.py       # segments → txt / srt
│   └── storage/
│       ├── audio/           # 上传的音频文件
│       └── exports/         # 导出的文本文件
├── frontend/                # React + Vite + TypeScript
├── tests/
│   └── test_equivalence.py  # 数学等价性测试（1e-4 红线）
├── start.sh                 # 一键启动脚本
└── README.md
```

---

## 测试

```bash
source .venv/bin/activate
PYTHONPATH=. python -m pytest tests/ -v
```

Phase 0 可运行（基线 smoke test）；Phase 2/3 测试已写好框架，等实现后去掉 `@pytest.mark.skip`。

### Benchmark

```bash
PYTHONPATH=. python -m backend.asr.benchmark --audio sample.wav --ref "参考文本"
```

---

## 开发路线图

| Phase | 内容                      | 文件                         | 状态       |
|-------|---------------------------|------------------------------|------------|
| 0     | MLX-Whisper 基线          | `asr/engine.py`              | ✅ 完成     |
| 2     | 稳态门控（跳过冗余帧）    | `asr/steady_gate.py`         | 🔲 待实现  |
| 3     | 块内闭式并行解码          | `asr/chunk_solver.py`        | 🔲 待实现  |
