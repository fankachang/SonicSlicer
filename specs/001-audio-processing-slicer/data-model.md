# Data Model: SonicSlicer 音訊處理與分段輸出

## 1. BatchJob

| 欄位 | 型別 | 說明 |
|------|------|------|
| `job_id` | UUID / str | 批次工作唯一識別碼 |
| `created_at` | datetime | 建立時間 |
| `settings` | `ProcessingSettings` | 共用處理設定 |
| `files` | list[`InputAudioFile`] | 待處理檔案清單 |
| `status` | enum | `draft` / `queued` / `running` / `awaiting_decision` / `completed` / `stopped` / `failed` |
| `max_concurrency` | int | 併發上限，預設取 CPU 邏輯核心數 |
| `progress` | `JobProgress` | 批次層級進度摘要 |
| `result` | `BatchResult` | 完成後結果 |

### 驗證規則

- 至少要有 1 個可支援輸入檔。
- `max_concurrency >= 1`。
- 只有 `draft` 狀態可進入 `queued`。

### 狀態轉移

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> queued
    queued --> running
    running --> awaiting_decision
    awaiting_decision --> running
    awaiting_decision --> stopped
    running --> completed
    running --> failed
    running --> stopped
```

## 2. InputAudioFile

| 欄位 | 型別 | 說明 |
|------|------|------|
| `file_id` | UUID / str | 檔案唯一識別碼 |
| `source_path` | Path | 來源檔完整路徑 |
| `display_name` | str | 顯示檔名 |
| `extension` | str | `.mp3` 或 `.wav` |
| `duration_seconds` | float | 原始長度 |
| `status` | enum | `pending` / `processing` / `success` / `failed` / `skipped` / `empty_output` |
| `failure_reason` | str? | 失敗或未輸出的原因 |
| `processed_artifact` | `ProcessedAudioArtifact`? | 去噪後中間產物 |
| `segments` | list[`OutputSegment`] | 最終輸出片段 |

### 驗證規則

- 副檔名必須為 `.mp3` 或 `.wav`。
- `source_path` 必須存在且可讀。

## 3. ProcessingSettings

| 欄位 | 型別 | 說明 |
|------|------|------|
| `silence_threshold_seconds` | float | 超過此秒數的靜默片段會被移除 |
| `segment_length_minutes` | float | 目標片段長度 |
| `overlap_seconds` | float | 相鄰片段重疊長度，預設 10 |
| `output_directory_mode` | enum | `source_directory` / `custom_directory` |
| `output_directory` | Path? | 自訂輸出目錄 |
| `naming_pattern` | str | 檔名格式，例如 `{source_name}_part{index}` |
| `overwrite_existing` | bool | 首版固定為 `true` |

### 驗證規則

- `silence_threshold_seconds > 0`
- `segment_length_minutes > 0`
- `overlap_seconds >= 0`
- `overlap_seconds < segment_length_minutes * 60`
- 自訂目錄模式下 `output_directory` 必須存在或可建立
- `naming_pattern` 至少包含來源檔識別與片段序號兩種資訊

## 4. ProcessedAudioArtifact

| 欄位 | 型別 | 說明 |
|------|------|------|
| `artifact_id` | UUID / str | 中間產物識別碼 |
| `source_file_id` | str | 對應輸入檔 |
| `sample_rate` | int | 取樣率 |
| `channels` | int | 聲道數 |
| `duration_seconds` | float | 去噪與靜默剔除後長度 |
| `pcm_path` | Path | 暫存 PCM 路徑 |
| `noise_profile` | dict | 背景噪音估計摘要 |
| `removed_silence_ranges` | list[`TimeRange`] | 被移除的靜默區段 |

### 驗證規則

- `duration_seconds >= 0`
- `sample_rate > 0`
- `channels >= 1`

## 5. OutputSegment

| 欄位 | 型別 | 說明 |
|------|------|------|
| `segment_id` | UUID / str | 片段識別碼 |
| `source_file_id` | str | 對應輸入檔 |
| `index` | int | 1-based 片段序號 |
| `start_seconds` | float | 在處理後音訊中的開始時間 |
| `end_seconds` | float | 在處理後音訊中的結束時間 |
| `overlap_from_previous_seconds` | float | 與前段重疊長度 |
| `output_path` | Path | 最終輸出檔路徑 |
| `format` | str | 與來源一致 |

### 驗證規則

- `index >= 1`
- `0 <= start_seconds < end_seconds`
- 第一段 `overlap_from_previous_seconds = 0`
- 其餘片段 `overlap_from_previous_seconds == settings.overlap_seconds`

## 6. BatchResult

| 欄位 | 型別 | 說明 |
|------|------|------|
| `job_id` | str | 對應批次工作 |
| `successful_files` | int | 成功產出檔案數 |
| `failed_files` | int | 失敗檔案數 |
| `empty_output_files` | int | 處理後無有效輸出的檔案數 |
| `stopped_by_user` | bool | 是否由使用者停止 |
| `file_results` | list[`FileResult`] | 每個檔案的處理摘要 |

## 7. Supporting Value Objects

### TimeRange

| 欄位 | 型別 | 說明 |
|------|------|------|
| `start_seconds` | float | 起始秒數 |
| `end_seconds` | float | 結束秒數 |

### JobProgress

| 欄位 | 型別 | 說明 |
|------|------|------|
| `total_files` | int | 檔案總數 |
| `completed_files` | int | 已完成檔案數 |
| `current_file_id` | str? | 目前處理檔案 |
| `percent` | float | 0-100 進度 |
| `active_workers` | int | 目前執行中的 worker 數量 |

### FileResult

| 欄位 | 型別 | 說明 |
|------|------|------|
| `file_id` | str | 檔案識別碼 |
| `status` | str | success / failed / empty_output / skipped |
| `message` | str | 結果訊息 |
| `output_paths` | list[Path] | 產出檔列表 |