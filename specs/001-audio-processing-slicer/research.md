# Phase 0 Research: SonicSlicer 音訊處理與分段輸出

## 決策 1：音訊處理堆疊採用 ffmpeg-python + numpy/scipy

- Decision: 以 ffmpeg-python 驅動 ffmpeg/ffprobe 完成格式探測、轉碼、裁切與匯出；以 numpy/scipy 在 PCM 層完成背景噪音抑制與靜默判定。
- Rationale: 使用者已明確選擇偏低階、可控的處理管線。ffmpeg-python 適合把 `.mp3`、`.wav` 的格式差異收斂到一致的 PCM 流，再由 numpy/scipy 對樣本做演算法處理，可避免高階函式庫在切段、覆寫與跨平台打包上的黑盒限制。
- Alternatives considered:
  - pydub + noisereduce + ffmpeg：開發快，但和既定技術選型不一致，且對細部管線控制較弱。
  - librosa + soundfile + noisereduce：分析能力強，但相依較重，首版需求不需要額外特徵分析。

## 決策 2：批次工作採用可控併發的 QThreadPool

- Decision: 使用 `QThreadPool` + `QRunnable` 建立逐檔任務，預設 `maxThreadCount` 取 CPU 邏輯核心數，並提供 UI 設定覆寫。
- Rationale: Qt 文件指出 `QThreadPool.maxThreadCount` 預設即依 `idealThreadCount()` 決定，且可透過 `setMaxThreadCount()` 調整，符合「先以核心數為預設，再允許使用者控制併發數量」的需求。這比單一 `QThread` 更能提升批次吞吐量，也比 `multiprocessing` 更容易和 PyQt6 訊號/槽及錯誤對話流程整合。
- Alternatives considered:
  - 單一 QThread 順序處理：實作最簡，但無法滿足已確認的可控併發方向。
  - multiprocessing：隔離性較好，但打包、IPC 與取消控制成本較高。

## 決策 3：將 ffmpeg/ffprobe 內嵌於打包產物

- Decision: 以 PyInstaller spec 顯式納入 ffmpeg/ffprobe binaries；Windows 產出單一 `.exe`，macOS 產出 `.app` bundle，兩者皆內含所需執行期。
- Rationale: 使用者要求成果對一般桌面使用者可直接執行，不依賴額外安裝。PyInstaller 文件說明 spec file 可用 `binaries=` 與 `datas=` 納入外部執行檔與資源，因此可把 ffmpeg 執行期納入凍結產物，降低部署摩擦。
- Alternatives considered:
  - 要求系統預先安裝 ffmpeg：部署簡單，但違反桌面工具可攜性期待。
  - 另做安裝器下載 ffmpeg：流程更複雜，首版不必要。

## 決策 4：不引入資料庫，以記憶體工作狀態 + 檔案系統為主

- Decision: `BatchJob` 與相關狀態僅存在於執行期記憶體；輸入、暫存與輸出一律落在檔案系統。
- Rationale: 規格沒有歷史工作查詢、偏好設定同步或多使用者需求。引入 SQLite 或其他資料庫只會增加部署與測試成本，對首版價值有限。
- Alternatives considered:
  - SQLite：可保存歷史，但目前沒有需求支撐。
  - JSON 任務日誌：可追蹤歷史，但仍屬額外持久化需求，暫不納入首版。

## 決策 5：桌面應用契約以「應用服務 + UI 事件」方式定義

- Decision: 不建立 HTTP API；改以 `BatchController` 命令、進度事件、錯誤決策事件與輸出命名規則作為契約。
- Rationale: 本產品是純桌面工具，對外互動只透過本機 UI。以契約文件約束 UI 和處理核心的邊界，能滿足 Speckit Phase 1 的 contract 需求，也能直接對應 contract test。
- Alternatives considered:
  - 建立本機 REST API：架構過重，增加埠管理與安全面。
  - 完全不寫 contract：會讓 UI 與核心整合點模糊，不利後續 tasks 與測試對齊。