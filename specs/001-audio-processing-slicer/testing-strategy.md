# Testing Strategy: SonicSlicer

## 1. 測試目標

本策略確保 SonicSlicer 在首版即覆蓋下列高風險行為：

- 去噪與靜默剔除後仍能保有有效內容
- 切段與重疊計算正確
- 批次併發與錯誤決策不造成 UI/狀態失真
- 打包產物具備自包含執行能力

## 2. 測試分層

### Unit Tests

涵蓋純邏輯與可預期計算：

- `AudioProcessor` 的靜默區段偵測與邊界判定
- `Slicer` 的切段、重疊、尾段不足長度輸出規則
- `validators` 的參數合法性檢查
- `naming_formatter` 的 token 轉譯與非法字元清理

### Contract Tests

涵蓋 UI 與應用層交界：

- `BatchController.start()` 對 `BatchJobRequest` 的欄位驗證
- 錯誤事件 payload 是否含 `file_name`、`reason`、`choices`
- 命名規則至少要求 `{source_name}` 與 `{index}`

### Integration Tests

涵蓋真實流程與外部相依：

- 以真實 `.mp3`、`.wav` 樣本執行完整處理流程
- 驗證 ffprobe 探測、ffmpeg 匯出與輸出覆寫
- 驗證批次中單檔失敗時，使用者可選擇繼續或停止
- 驗證 `QThreadPool` 在多檔情境下的進度彙整與完成事件

### Packaging Smoke Tests

- Windows `.exe` 啟動、讀取音檔、產出結果
- macOS `.app` 啟動、讀取音檔、產出結果
- 驗證打包產物內含 ffmpeg/ffprobe 並能被 gateway 找到

## 3. 測試資料策略

- 建立小型固定音訊樣本集，涵蓋：
  - 穩定背景噪音
  - 長靜默片段
  - 音訊長度短於切段長度
  - 損毀輸入檔
- 樣本需小而可重複，避免測試時間過長。

## 4. Release Gates

以下項目為發版阻擋條件：

1. `tests/unit` 全數通過。
2. `tests/contract` 全數通過。
3. 至少 1 組 `.mp3` 與 1 組 `.wav` 的整合測試通過。
4. 重疊秒數大於等於切段長度時，必須正確阻止啟動。
5. 單檔失敗時，錯誤對話流程必須提供 `continue` 與 `stop` 決策。
6. Windows `.exe` 與 macOS `.app` 冒煙測試通過。

## 5. 非阻擋但建議追蹤

- 去噪主觀音質評估
- 大批次效能基準
- 長時間執行下的暫存目錄清理觀測