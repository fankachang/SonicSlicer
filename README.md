# SonicSlicer

**SonicSlicer** 是一款專業的批次音訊處理桌面工具（PyQt6 + ffmpeg），支援去背景噪音、靜默剔除與分段輸出。

## 功能摘要

- 批次處理 `.mp3` / `.wav` 音訊檔
- 背景噪音抑制（頻譜閘控）
- 超過閾值的靜默片段剔除
- 依設定分段輸出，支援片段重疊
- 自訂命名格式與輸出目錄
- 單一可執行檔（Windows `.exe` / macOS `.app`），不依賴系統 ffmpeg

## 開發啟動

```bash
# 1. 建立虛擬環境
python3.11 -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows

# 2. 安裝依賴
pip install -r requirements.txt

# 3. 啟動應用程式
python -m sonicslicer.app
```

## 執行測試

```bash
# 全部測試
pytest tests/ -q

# 分層執行
pytest tests/unit -q
pytest tests/contract -q
pytest tests/integration -q
```

## 打包（Windows / macOS）

1. 將平台對應的 `ffmpeg` / `ffprobe` 執行檔放入：
   ```
   src/sonicslicer/infrastructure/packaging/bundled_binaries/
   ```

2. 執行 PyInstaller：
   ```bash
   pyinstaller src/sonicslicer/infrastructure/packaging/sonic_slicer.spec --noconfirm
   ```

3. 產物位於 `dist/SonicSlicer/`（目錄模式）或 macOS `.app`

詳見 [specs/001-audio-processing-slicer/quickstart.md](specs/001-audio-processing-slicer/quickstart.md)
