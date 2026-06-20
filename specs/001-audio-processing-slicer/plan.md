# Implementation Plan: SonicSlicer 音訊處理與分段輸出

**Branch**: `001-audio-processing-slicer` | **Date**: 2026-06-19 | **Spec**: `specs/001-audio-processing-slicer/spec.md`

**Input**: Feature specification from `/specs/001-audio-processing-slicer/spec.md`

## Summary

SonicSlicer 將以 PyQt6 桌面應用程式形式提供批次音訊清理與分段輸出能力。核心處理管線採用 ffmpeg-python 驅動 ffmpeg/ffprobe，搭配 numpy/scipy 完成取樣層級的背景噪音抑制與靜默區段判定；批次執行模型採用可控制併發數的 QThreadPool，**預設併發上限為 2，允許使用者調整範圍為 1 至 8**（依 FR-016）。輸出採來源格式保留、可覆寫同名檔、最後不足長度仍輸出，並以 PyInstaller 產出 Windows 單一 `.exe` 與 macOS `.app`，兩者皆內含 ffmpeg 執行期。

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: PyQt6, ffmpeg-python, numpy, scipy, pytest, pytest-qt, PyInstaller

**Storage**: N/A；僅使用本機檔案系統與暫存目錄

**Testing**: pytest、pytest-qt、整合測試（實際音訊樣本 + ffmpeg 子流程）

**Target Platform**: Windows 11+、macOS 13+

**Project Type**: Desktop app

**Performance Goals**（期望值，非 release gate）：3 個 60 分鐘以內音訊檔的批次工作可在單機上穩定執行；UI 在處理期間維持可回應；進度更新延遲低於 500ms

**Constraints**: 離線可用；僅支援 `.mp3`、`.wav`；輸出需覆蓋同名檔；不得因單一檔案失敗中斷整體狀態回報；打包後不可依賴使用者自行安裝 ffmpeg

**Scale/Scope**: 首版聚焦單機桌面批次工具；單次批次以數十個音檔為上限；無帳號、無資料庫、無遠端 API

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

目前 `.specify/memory/constitution.md` 仍為樣板內容，故本次以專案強制規則與規格文件作為有效治理基準。

| Gate | 依據 | 結果 |
|------|------|------|
| 文件與使用者可見產物必須使用正體中文 | AGENTS.md | PASS |
| 不得過度設計，必須沿用已知核心類別 `AudioProcessor`、`Slicer` | AGENTS.md + spec.md | PASS |
| 規格未明確之處需先完成決策或研究，不得猜測 | AGENTS.md + copilot-instructions | PASS |
| 實作規劃需具備 TDD 導向的測試策略 | AGENTS.md | PASS |
| 不得虛構外部 API；若無對外網路介面，需改以桌面應用契約描述 | AGENTS.md | PASS |

Phase 1 設計複核結果：維持 PASS，無需例外豁免。

## Phase 0 Research Summary

研究結果詳見 `research.md`，本次已解決的關鍵設計決策如下：

1. 音訊處理堆疊採用 ffmpeg-python + numpy/scipy，而非高階封裝函式庫。
2. 批次處理採用可設定 `maxThreadCount` 的 QThreadPool。
3. 發佈產物內嵌 ffmpeg/ffprobe，避免外部系統相依。
4. 無資料庫；工作狀態維持於記憶體，結果以檔案系統為唯一持久化介面。

## Architecture

### Layer Diagram

```mermaid
flowchart TD
    UI[PyQt6 UI Layer\nMainWindow / Dialogs / Progress View] --> APP[Application Layer\nBatchController / JobValidator / NamingFormatter]
    APP --> WORKER[Worker Layer\nQThreadPool / QRunnable Tasks]
    WORKER --> DOMAIN[Domain Services\nAudioProcessor / Slicer]
    DOMAIN --> INFRA[Infrastructure Layer\nFFmpegGateway / FileSystemGateway / PackagerConfig]
    INFRA --> FS[(Local File System)]
    INFRA --> FFMPEG[[Bundled ffmpeg / ffprobe]]
```

### Responsibilities

| Layer | 責任 |
|------|------|
| UI Layer | 檔案選取、參數輸入、錯誤確認、進度與結果呈現 |
| Application Layer | 批次工作組裝、參數驗證、併發排程、取消/繼續決策、命名格式解析 |
| Worker Layer | 將單檔工作包裝為可排程任務，向 UI 發送進度與錯誤事件 |
| Domain Services | `AudioProcessor` 執行去噪與靜默剔除；`Slicer` 計算切段與重疊區間 |
| Infrastructure Layer | 操作 ffmpeg/ffprobe、管理暫存檔、輸出檔覆寫、PyInstaller 打包設定 |

## API And Interface Design

本功能沒有 HTTP / RPC / DB API；對外介面為桌面 UI 與內部應用服務契約。

### Internal Service Interfaces

| Interface | Purpose |
|----------|---------|
| `BatchController.start(job_request)` | 啟動批次工作並建立任務佇列 |
| `BatchController.handle_file_error(file_id, decision)` | 接收使用者於錯誤對話框中的繼續/停止決策 |
| `AudioProcessor.process(input_file, settings)` | 產生去噪且已剔除靜默的標準化音訊資產 |
| `Slicer.slice(processed_audio, settings)` | 依分段長度與重疊秒數輸出片段定義 |
| `OutputWriter.write(segments, naming_rule, output_dir)` | 覆寫或建立最終輸出檔 |

### User-Facing Contract Artifacts

- `contracts/desktop-batch-processing-contract.md`

## Data Storage Design

### Persistence

- 不引入資料庫。
- `BatchJob`、`InputAudioFile`、`ProcessingSettings`、`BatchResult` 全部為執行期記憶體物件。
- 唯一持久化資料為輸入音檔、暫存 PCM/中間檔、最終輸出片段與打包資產。

### Temporary File Strategy

- 每個輸入檔建立獨立暫存工作目錄，避免併發任務互相覆蓋。
- 任務成功後刪除中間檔；任務失敗時保留診斷資訊至該工作目錄，供錯誤報告引用。
- UI 僅暴露最終輸出目錄，不暴露暫存路徑給一般使用者。

## Project Structure

### Documentation (this feature)

```text
specs/001-audio-processing-slicer/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── testing-strategy.md
├── contracts/
│   └── desktop-batch-processing-contract.md
└── tasks.md
```

### Source Code (repository root)

```text
src/
└── sonicslicer/
    ├── app.py
    ├── application/
    │   ├── batch_controller.py
    │   ├── dto.py
    │   ├── naming_formatter.py
    │   └── validators.py
    ├── domain/
    │   ├── audio_processor.py
    │   ├── slicer.py
    │   └── models.py
    ├── infrastructure/
    │   ├── ffmpeg_gateway.py
    │   ├── filesystem_gateway.py
    │   ├── output_writer.py
    │   └── packaging/
    │       ├── sonic_slicer.spec
    │       └── bundled_binaries/
    ├── ui/
    │   ├── main_window.py
    │   ├── dialogs.py
    │   └── viewmodels.py
    └── workers/
        ├── batch_pool.py
        └── processing_task.py

tests/
├── contract/
│   └── test_desktop_batch_processing_contract.py
├── integration/
│   ├── test_batch_workflow.py
│   └── fixtures/
└── unit/
    ├── test_audio_processor.py
    ├── test_slicer.py
    ├── test_naming_formatter.py
    └── test_validators.py
```

**Structure Decision**: 採單一桌面應用專案結構，將 UI、應用協調、領域邏輯與基礎設施明確分層。這比直接把所有邏輯塞進單一 `main.py` 更能支撐批次併發、打包與測試，同時仍維持簡單的單一執行目標。

## Delivery Plan

### Phase 1: Processing Core

1. 實作 `FFmpegGateway`，負責探測、轉碼、取樣資訊與輸出覆寫。
2. 實作 `AudioProcessor`，完成背景噪音取樣、頻譜抑制與靜默區段剔除。
3. 實作 `Slicer`，依分鐘/秒數設定計算片段與重疊區間。

### Phase 2: Batch Orchestration

1. 實作 `BatchController`、DTO、驗證器與命名格式器。
2. 實作 `QThreadPool` 任務排程、進度事件與失敗決策流程。
3. 補齊契約測試與關鍵整合測試。

### Phase 3: UI And Packaging

1. 實作 PyQt6 主視窗、輸入表單、結果清單與錯誤對話框。
2. 建立 PyInstaller spec，封裝 ffmpeg/ffprobe 與平台圖示。
3. 進行 Windows/macOS 冒煙驗證。

## Risks And Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| 自製 numpy/scipy 去噪流程效果不足 | 音質不穩定、使用者不信任 | 先以穩定背景噪音抑制作為 MVP 範圍，建立樣本回歸測試與基準音檔 |
| 併發數過高造成磁碟 I/O 爭用 | UI 卡頓、處理時間反增 | 預設併發數採 CPU 邏輯核心數，並限制不超過待處理檔數 |
| ffmpeg 打包遺漏執行期檔案 | 打包產物無法啟動 | 在 PyInstaller spec 顯式列入 binaries，並做平台冒煙測試 |
| 最後片段與重疊計算錯誤 | 分段內容缺漏或重複 | 以時間軸邊界測試覆蓋 0、剛好、超長、尾段不足四類案例 |

## Complexity Tracking

本次設計無需額外複雜度豁免。
