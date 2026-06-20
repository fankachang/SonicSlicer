# Tasks: SonicSlicer 音訊處理與分段輸出

**Input**: 設計文件來自 `/specs/001-audio-processing-slicer/`

**Prerequisites**: plan.md、spec.md、research.md、data-model.md、contracts/desktop-batch-processing-contract.md、quickstart.md、testing-strategy.md

**Tests**: 本功能已在規格與專案規則中要求採 TDD 導向規劃，因此每個 User Story 皆先建立對應測試，再進入實作。

**Organization**: 任務依 User Story 分組，確保每個故事都可獨立實作、測試與驗證。

## 格式說明

- `[P]`: 可平行執行（不同檔案且不依賴未完成任務）
- `[US1]`、`[US2]`、`[US3]`: 對應 spec.md 中的使用者故事
- 每個任務皆包含：Dependency、DoD、複雜度評估、Front-End/Back-End/DB 分類

## Phase 1: Setup（共享基礎建設）

**Purpose**: 建立專案骨架、依賴與測試入口，讓後續功能能依計畫結構實作。

- [ ] T001 建立 Python 桌面專案依賴清單於 `requirements.txt`
  Dependency: 無
  DoD: `requirements.txt` 已列出 PyQt6、ffmpeg-python、numpy、scipy、pytest、pytest-qt、PyInstaller，且版本策略與 plan.md 一致。
  複雜度評估: 簡單
  分類: Back-End

- [ ] T002 建立應用程式與測試目錄骨架於 `src/sonicslicer/app.py`、`src/sonicslicer/application/`、`src/sonicslicer/domain/`、`src/sonicslicer/infrastructure/`、`src/sonicslicer/ui/`、`src/sonicslicer/workers/`、`tests/`
  Dependency: T001
  DoD: plan.md 定義的目錄結構已建立，`src/sonicslicer/app.py` 可作為應用程式入口，測試目錄已具備 unit、contract、integration 分層。
  複雜度評估: 簡單
  分類: Back-End

- [ ] T003 [P] 建立 pytest 與測試樣本說明於 `pytest.ini`、`tests/integration/fixtures/README.md`
  Dependency: T001
  DoD: pytest 可辨識 `tests/unit`、`tests/contract`、`tests/integration`，且測試樣本需求已依 quickstart.md 與 testing-strategy.md 記錄。
  複雜度評估: 簡單
  分類: Back-End

---

## Phase 2: Foundational（所有故事的阻塞前置）

**Purpose**: 實作所有 User Story 共用的資料結構、基礎設施與排程骨幹。

**Critical**: 本階段完成前，不可開始任一 User Story 實作。

- [ ] T004 建立核心資料模型於 `src/sonicslicer/domain/models.py`
  Dependency: T002
  DoD: `BatchJob`、`InputAudioFile`、`ProcessingSettings`、`ProcessedAudioArtifact`、`OutputSegment`、`BatchResult` 與 supporting value objects 已依 data-model.md 定義完成。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T005 [P] 建立應用層 DTO 與 job request 結構於 `src/sonicslicer/application/dto.py`
  Dependency: T004
  DoD: `BatchJobRequest` 與 UI/worker 間傳遞所需 DTO 已定義完成，欄位與 `desktop-batch-processing-contract.md` 一致。
  複雜度評估: 簡單
  分類: Back-End

- [ ] T006 [P] 建立 ffmpeg 與檔案系統 gateway 骨幹於 `src/sonicslicer/infrastructure/ffmpeg_gateway.py`、`src/sonicslicer/infrastructure/filesystem_gateway.py`
  Dependency: T002
  DoD: 已建立 ffprobe 探測、轉碼、裁切、輸出覆寫與暫存工作目錄的抽象介面與最小可呼叫實作骨幹。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T007 [P] 建立共用驗證與命名規則骨幹於 `src/sonicslicer/application/validators.py`、`src/sonicslicer/application/naming_formatter.py`
  Dependency: T005
  DoD: 已建立設定驗證與命名格式解析的函式/類別骨幹，支援後續故事擴充。
  複雜度評估: 簡單
  分類: Back-End

- [ ] T008 建立 worker pool 與處理任務骨幹於 `src/sonicslicer/workers/batch_pool.py`、`src/sonicslicer/workers/processing_task.py`
  Dependency: T004, T006
  DoD: 已具備 `QThreadPool`/`QRunnable` 任務封裝、訊號/事件骨幹與可設定併發上限的基本排程能力。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T009 建立批次控制器與基礎 view model 骨幹於 `src/sonicslicer/application/batch_controller.py`、`src/sonicslicer/ui/viewmodels.py`
  Dependency: T005, T008
  DoD: `BatchController.start()` 的基本生命週期、批次狀態儲存骨幹與 UI 可訂閱的 view model 欄位已建立。
  複雜度評估: 複雜
  分類: Front-End

- [ ] T010 [P] 建立 OutputWriter 模組於 `src/sonicslicer/infrastructure/output_writer.py`
  Dependency: T004, T006
  DoD: `OutputWriter.write(segments, naming_rule, output_dir)` 已實作，支援覆寫既有檔案與產生唯一檔名，與 `desktop-batch-processing-contract.md` 一致。
  複雜度評估: 簡單
  分類: Back-End

**Checkpoint**: 共用資料結構、處理骨幹與排程管線已就位，User Story 可開始分階段實作。

---

## Phase 3: User Story 1 - 批次清理並分段輸出音訊（Priority: P1）

**Goal**: 使用者能選取多個 `.mp3`/`.wav` 檔並執行去噪、靜默剔除與分段輸出。

**Independent Test**: 以多個 `.mp3` 與 `.wav` 建立批次工作，啟動處理後，每個成功檔案都會產出對應片段，UI 會顯示目前檔案與整體進度。

### Tests for User Story 1

- [ ] T011 [P] [US1] 撰寫去噪與靜默剔除單元測試於 `tests/unit/test_audio_processor.py`
  Dependency: T004, T006
  DoD: 測試涵蓋背景噪音抑制、長靜默剔除與處理後空內容判定，且在實作前先失敗。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T012 [P] [US1] 撰寫切段與重疊計算單元測試於 `tests/unit/test_slicer.py`
  Dependency: T004
  DoD: 測試涵蓋固定分段、尾段不足長度仍輸出、第二段起始帶重疊內容等規則，且在實作前先失敗。
  複雜度評估: 簡單
  分類: Back-End

- [ ] T013 [US1] 撰寫批次預設流程整合測試於 `tests/integration/test_batch_workflow.py`
  Dependency: T008, T009, T011, T012
  DoD: 測試覆蓋多檔批次、預設輸出目錄、成功產出至少一段與進度事件更新，且在實作前先失敗。
  複雜度評估: 複雜
  分類: Back-End

### Implementation for User Story 1

- [ ] T014 [US1] 實作背景噪音抑制與靜默剔除流程於 `src/sonicslicer/domain/audio_processor.py`
  Dependency: T011
  DoD: `AudioProcessor.process()` 可完成去噪、靜默區段移除與 `ProcessedAudioArtifact` 產出，並使 `tests/unit/test_audio_processor.py` 通過。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T015 [US1] 實作分段與重疊演算法於 `src/sonicslicer/domain/slicer.py`
  Dependency: T012
  DoD: `Slicer.slice()` 可依分鐘與秒數設定產生連續片段與尾段輸出，並使 `tests/unit/test_slicer.py` 通過。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T016 [US1] 串接單檔處理管線於 `src/sonicslicer/workers/processing_task.py`
  Dependency: T014, T015
  DoD: worker 可依序執行探測、去噪、靜默剔除、切段與暫存/輸出準備，並向上層送出進度事件。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T017 [US1] 完成批次啟動、進度彙整與結果更新於 `src/sonicslicer/application/batch_controller.py`
  Dependency: T013, T016
  DoD: `BatchController.start()` 可對多檔案建立任務佇列、彙整整體進度、更新 `BatchResult`，並使預設流程整合測試通過。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T018 [US1] 建立主視窗檔案清單、進度區與執行入口於 `src/sonicslicer/ui/main_window.py`、`src/sonicslicer/ui/viewmodels.py`
  Dependency: T017
  DoD: 使用者可選取多個支援音檔、啟動批次、看到目前檔案與整體進度，且 UI 狀態與 `BatchController` 同步。
  複雜度評估: 複雜
  分類: Front-End

**Checkpoint**: US1 已可獨立完成多檔批次處理與分段輸出，是首個可展示的 MVP。

---

## Phase 4: User Story 2 - 自訂分段與輸出規則（Priority: P1）

**Goal**: 使用者能調整靜默閾值、分段長度、重疊秒數、命名格式、輸出路徑與併發上限。

**Independent Test**: 對單一長音訊同時驗證預設與自訂值，確認片段長度、重疊秒數、命名格式與輸出位置均符合設定。

### Tests for User Story 2

- [ ] T019 [P] [US2] 撰寫參數合法性單元測試於 `tests/unit/test_validators.py`
  Dependency: T007
  DoD: 測試涵蓋靜默閾值、切段長度、重疊秒數、輸出路徑、併發上限與不支援副檔名等驗證情境，且在實作前先失敗。
  複雜度評估: 簡單
  分類: Back-End

- [ ] T020 [P] [US2] 撰寫命名格式單元測試於 `tests/unit/test_naming_formatter.py`
  Dependency: T007
  DoD: 測試涵蓋 `{source_name}`、`{index}`、`{ext}` token、非法字元清理與缺少必要 token 的錯誤情境，且在實作前先失敗。
  複雜度評估: 簡單
  分類: Back-End

- [ ] T021 [US2] 撰寫啟動契約與命名規則測試於 `tests/contract/test_desktop_batch_processing_contract.py`
  Dependency: T005, T019, T020
  DoD: 契約測試驗證 `BatchController.start()` 的 request 欄位驗證、命名格式限制與自訂輸出目錄語意，且在實作前先失敗。
  複雜度評估: 複雜
  分類: Back-End

### Implementation for User Story 2

- [ ] T022 [US2] 完成設定驗證規則於 `src/sonicslicer/application/validators.py`
  Dependency: T019
  DoD: 驗證器可阻止不合法參數啟動處理，並使 `tests/unit/test_validators.py` 通過。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T023 [US2] 完成命名格式轉譯與檔名清理於 `src/sonicslicer/application/naming_formatter.py`
  Dependency: T020
  DoD: 命名格式器可正確展開 token 並清除非法字元，且使 `tests/unit/test_naming_formatter.py` 通過。
  複雜度評估: 簡單
  分類: Back-End

- [ ] T024 [US2] 完成自訂輸出目錄與覆寫策略於 `src/sonicslicer/infrastructure/filesystem_gateway.py`
  Dependency: T022, T023
  DoD: 輸出可寫入來源目錄或單一自訂目錄，遇同名檔可直接覆寫，並符合 FR-011、FR-012。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T025 [US2] 讓批次控制器套用自訂設定與命名規則於 `src/sonicslicer/application/batch_controller.py`、`src/sonicslicer/application/dto.py`
  Dependency: T021, T022, T023, T024
  DoD: `BatchController.start()` 可接受自訂設定、正確建立每檔輸出規則，並使契約測試通過。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T026 [US2] 建立設定表單與輸出規則 UI 於 `src/sonicslicer/ui/main_window.py`、`src/sonicslicer/ui/viewmodels.py`
  Dependency: T025
  DoD: UI 可輸入靜默閾值、切段長度、重疊秒數、命名格式、輸出路徑與併發上限，且欄位值能正確反映到 job request。
  複雜度評估: 複雜
  分類: Front-End

**Checkpoint**: US2 完成後，產品已可支援不同工作流程的輸出規則與參數設定。

---

## Phase 5: User Story 3 - 在錯誤與邊界情況下保持可控（Priority: P2）

**Goal**: 使用者在參數錯誤或單檔失敗時，能得到明確訊息並決定是否繼續其餘工作。

**Independent Test**: 批次中混入損毀檔案，並分別測試合法與不合法設定；系統必須阻止無效開始，或在執行中提供 continue/stop 決策。

### Tests for User Story 3

- [ ] T027 [US3] 擴充錯誤事件與決策契約測試於 `tests/contract/test_desktop_batch_processing_contract.py`
  Dependency: T021
  DoD: 契約測試驗證 `file_error` payload 包含檔名、錯誤原因、recoverable 與 `continue/stop` 選項，且在實作前先失敗。
  複雜度評估: 簡單
  分類: Back-End

- [ ] T028 [US3] 撰寫錯誤控制與邊界情境整合測試於 `tests/integration/test_batch_workflow.py`
  Dependency: T017, T022, T024, T027
  DoD: 測試涵蓋損毀檔案、使用者選擇 continue/stop、重疊秒數不合法、空輸出與 skipped 結果，且在實作前先失敗。
  複雜度評估: 複雜
  分類: Back-End

### Implementation for User Story 3

- [ ] T029 [US3] 完成檔案錯誤決策流程於 `src/sonicslicer/application/batch_controller.py`
  Dependency: T027, T028
  DoD: `handle_file_error(job_id, file_id, decision)` 可支援 continue/stop、保留已完成輸出並正確標記剩餘任務狀態。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T030 [US3] 完成 worker 失敗回報與可恢復暫停機制於 `src/sonicslicer/workers/batch_pool.py`、`src/sonicslicer/workers/processing_task.py`
  Dependency: T029
  DoD: 單檔失敗時可送出 recoverable 錯誤事件、暫停待決策工作流，並於 continue/stop 後恢復或終止剩餘任務。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T031 [US3] 建立驗證錯誤與 continue/stop 對話框於 `src/sonicslicer/ui/dialogs.py`、`src/sonicslicer/ui/main_window.py`
  Dependency: T029, T030
  DoD: UI 可在啟動前顯示欄位驗證錯誤，執行中顯示檔名與失敗原因，並讓使用者做出 continue/stop 決策。
  複雜度評估: 複雜
  分類: Front-End

**Checkpoint**: US3 完成後，批次工作在錯誤與邊界情況下仍可被使用者控制與理解。

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: 完成打包、自動化驗證與跨故事收尾。

- [ ] T032 [P] 建立 PyInstaller 打包設定與內嵌 ffmpeg 清單於 `src/sonicslicer/infrastructure/packaging/sonic_slicer.spec`
  Dependency: T018, T026, T031
  DoD: spec 檔已納入應用程式入口、ffmpeg/ffprobe binaries 與必要資源，符合 Windows `.exe` 與 macOS `.app` 打包需求。
  複雜度評估: 複雜
  分類: Back-End

- [ ] T033 [P] 補齊打包與本機驗證操作文件於 `README.md`、`specs/001-audio-processing-slicer/quickstart.md`
  Dependency: T032
  DoD: README 與 quickstart 已包含開發啟動、pytest 指令、Windows/macOS 打包與 Scenario A/B/C 驗證步驟。
  複雜度評估: 簡單
  分類: Front-End

- [ ] T034 完成最終回歸與 release gate 對照於 `tests/unit/`、`tests/contract/`、`tests/integration/test_batch_workflow.py`
  Dependency: T018, T026, T031, T032
  DoD: `tests/unit`、`tests/contract`、`tests/integration` 的核心案例已可覆蓋 testing-strategy.md 定義的 release gates，且缺口已補齊。
  複雜度評估: 複雜
  分類: Back-End

---

## Dependencies & Execution Order

### Phase Dependencies

- Phase 1 → 建立依賴、目錄與測試入口。
- Phase 2 → 依賴 Phase 1，且阻塞所有 User Story。
- Phase 3（US1）→ 依賴 Phase 2，為 MVP 主流程。
- Phase 4（US2）→ 依賴 Phase 2；可在 US1 基礎上增強設定與輸出規則。
- Phase 5（US3）→ 依賴 Phase 2，並建議在 US1、US2 穩定後實作以驗證錯誤控制全流程。
- Phase 6 → 依賴所有目標 User Story 完成。

### User Story Dependencies

- US1: 無其他故事依賴，是 MVP。
- US2: 不阻塞 US1，但需要沿用 Phase 2 的 DTO、驗證骨幹與輸出 gateway。
- US3: 依賴 US1 的批次執行能力與 US2 的驗證邏輯，才能完整處理 continue/stop 與非法參數情境。

### Within Each User Story

- 測試任務必須先建立並先失敗，再進入實作。
- 領域/驗證邏輯先於控制器與 UI。
- 控制器先於 UI 對接。
- 整合測試通過後，該故事才算完成。

## Parallel Opportunities

- Setup 可平行：T003 可在 T002 進行後獨立整理測試設定。
- Foundational 可平行：T005、T006、T007 可在 T004/T002 完成後分流處理。
- US1 可平行：T011、T012 可同時撰寫；其後 `audio_processor.py` 與 `slicer.py` 可分開實作。
- US2 可平行：T019、T020 可同時撰寫；其後 `validators.py` 與 `naming_formatter.py` 可分開實作。
- Polish 可平行：T031 與文件準備可由不同成員接手，但 T032 仍需等 T031 完成後補齊實際步驟。

## Parallel Example: User Story 1

```text
Task T011: tests/unit/test_audio_processor.py
Task T012: tests/unit/test_slicer.py

Task T014: src/sonicslicer/domain/audio_processor.py
Task T015: src/sonicslicer/domain/slicer.py
```

## Parallel Example: User Story 2

```text
Task T019: tests/unit/test_validators.py
Task T020: tests/unit/test_naming_formatter.py

Task T022: src/sonicslicer/application/validators.py
Task T023: src/sonicslicer/application/naming_formatter.py
```

## Parallel Example: User Story 3

```text
Task T027: tests/contract/test_desktop_batch_processing_contract.py
Task T028: tests/integration/test_batch_workflow.py
```

## Implementation Strategy

### MVP First

1. 完成 Phase 1。
2. 完成 Phase 2。
3. 完成 Phase 3（US1）。
4. 以 quickstart Scenario A/B 驗證多檔批次主流程。
5. 通過後再擴充 US2、US3。

### Incremental Delivery

1. Setup + Foundational 完成後，先交付 US1 作為可展示 MVP。
2. US2 補齊進階設定與輸出規則。
3. US3 補齊錯誤控制與邊界情況處理。
4. 最後進入打包與 release gate 驗證。

## Notes

- 本功能無資料庫需求，因此本次任務分類中沒有 DB 任務。
- 所有任務已採 Speckit checklist 格式，並附上 Dependency、DoD、複雜度評估、Front-End/Back-End/DB 分類。
- `hooks.after_tasks` 於 `.specify/extensions.yml` 中未定義，因此本次無需執行 tasks 階段的後置 hook。