# Desktop Batch Processing Contract

## 1. Scope

本契約定義 SonicSlicer 桌面 UI 與批次處理核心之間的互動邊界。此功能無對外網路 API；所有契約均為應用內部命令、事件與資料格式。

## 2. Commands

### 2.1 Start Batch Job

**Caller**: UI Layer  
**Callee**: `BatchController`

```python
start(job_request: BatchJobRequest) -> str
```

#### BatchJobRequest

```json
{
  "files": [
    "/absolute/path/session01.mp3",
    "/absolute/path/session02.wav"
  ],
  "settings": {
    "silence_threshold_seconds": 2.0,
    "segment_length_minutes": 10.0,
    "overlap_seconds": 10.0,
    "output_directory_mode": "source_directory",
    "output_directory": null,
    "naming_pattern": "{source_name}_part{index}",
    "overwrite_existing": true
  },
  "max_concurrency": 8
}
```

#### Validation Rules

- `files` 不可為空。
- 所有檔案必須存在，且副檔名為 `.mp3` 或 `.wav`。
- `segment_length_minutes * 60 > overlap_seconds`。
- `silence_threshold_seconds > 0`。

#### Response

- 成功：回傳 `job_id`
- 失敗：拋出 `ValidationError`，包含欄位與訊息

### 2.2 Resolve File Error

**Caller**: UI Layer  
**Callee**: `BatchController`

```python
handle_file_error(job_id: str, file_id: str, decision: str) -> None
```

#### Allowed Values

- `decision = "continue"`
- `decision = "stop"`

## 3. Events

### 3.1 Job Progress Event

**Emitter**: Worker / Application Layer  
**Consumer**: UI Layer

```json
{
  "event": "job_progress",
  "job_id": "job-123",
  "current_file": "session01.mp3",
  "completed_files": 1,
  "total_files": 3,
  "active_workers": 2,
  "percent": 33.33,
  "stage": "slicing"
}
```

### 3.2 File Error Event

```json
{
  "event": "file_error",
  "job_id": "job-123",
  "file_id": "file-002",
  "file_name": "broken.wav",
  "reason": "ffprobe 無法解析輸入檔案",
  "recoverable": true,
  "choices": ["continue", "stop"]
}
```

### 3.3 Job Completed Event

```json
{
  "event": "job_completed",
  "job_id": "job-123",
  "successful_files": 2,
  "failed_files": 1,
  "empty_output_files": 0,
  "stopped_by_user": false
}
```

## 4. Naming Pattern Contract

### Supported Tokens

| Token | 說明 |
|------|------|
| `{source_name}` | 不含副檔名的來源檔名 |
| `{index}` | 1-based 片段序號 |
| `{ext}` | 來源副檔名，不含句點 |

### Constraints

- 模式必須至少包含 `{source_name}` 與 `{index}`。
- 轉譯後檔名不可包含作業系統非法字元。
- 若產出路徑已存在，系統直接覆寫。

## 5. Processing Guarantees

- 成功處理的檔案至少產出 1 個片段，除非去噪與靜默剔除後音訊為空。
- 從第二段開始，每段起始都包含前一段結尾的 `overlap_seconds`。
- 最後剩餘內容不足目標長度時仍須輸出，只要仍含有效音訊內容。

## 6. Failure Semantics

- 單一檔案失敗不會自動終止整批工作。
- UI 必須在收到 `file_error` 後要求使用者做出 `continue` 或 `stop` 決策。
- 若使用者選擇 `stop`，已完成產物保留，未開始工作標記為 `skipped`。