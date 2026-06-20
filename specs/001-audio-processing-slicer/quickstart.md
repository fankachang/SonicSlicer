# Quickstart: SonicSlicer Feature Validation

## 1. 目的

本文件定義 SonicSlicer 完成實作後的最小驗證流程，用來確認批次處理、錯誤控制、切段與打包產物符合規格。

## 2. 前置條件

- Python 3.11+
- 已安裝專案依賴：`pip install -r requirements.txt`
- 測試環境可執行 ffmpeg/ffprobe
- 測試樣本：
  - 1 個含穩定背景噪音的 `.mp3`
  - 1 個含超過 2 秒靜默片段的 `.wav`
  - 1 個損毀或不可解析的音檔

## 3. 本機開發驗證

### Scenario A：單檔預設處理

1. 啟動應用程式：`python -m sonicslicer.app`
2. 選取 1 個 `.mp3` 檔。
3. 使用預設值：靜默閾值 2 秒、切段 10 分鐘、重疊 10 秒。
4. 開始處理。

**Expected**

- UI 顯示目前檔案與進度。
- 輸出位於來源目錄。
- 若處理後長度不足 10 分鐘，仍產出 1 段。

### Scenario B：多檔批次與自訂輸出

1. 選取 3 個支援音檔。
2. 設定切段長度 10 分鐘、重疊 10 秒、輸出目錄為自訂資料夾。
3. 設定命名格式：`{source_name}_part{index}`。
4. 以預設併發數執行。

**Expected**

- 每個成功檔案都在目標資料夾中產生對應片段。
- 第二段起始應含前一段尾端 10 秒內容。
- 同名輸出直接被覆寫。

### Scenario C：錯誤與繼續決策

1. 在批次中混入 1 個損毀檔案。
2. 啟動批次處理。
3. 當錯誤對話框出現時先選擇 `continue`，再重跑一次選擇 `stop`。

**Expected**

- 對話框顯示失敗檔名與可理解原因。
- 選擇 `continue` 時，其餘檔案繼續處理。
- 選擇 `stop` 時，已完成輸出保留，剩餘工作終止。

## 4. 自動化測試指令

```bash
pytest tests/unit -q
pytest tests/contract -q
pytest tests/integration -q
```

## 5. 打包驗證

### Windows

```bash
pyinstaller src/sonicslicer/infrastructure/packaging/sonic_slicer.spec --noconfirm
```

**Expected**

- 產出單一 `.exe`
- 在未預先安裝 ffmpeg 的測試機上可啟動並完成 Scenario A

### macOS

```bash
pyinstaller src/sonicslicer/infrastructure/packaging/sonic_slicer.spec --noconfirm
```

**Expected**

- 產出 `.app`
- `.app` 內含 ffmpeg/ffprobe binaries
- 在乾淨測試環境可啟動並完成 Scenario A

## 6. 參考文件

- `data-model.md`
- `testing-strategy.md`
- `contracts/desktop-batch-processing-contract.md`