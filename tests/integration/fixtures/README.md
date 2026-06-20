# 整合測試音訊樣本說明

本目錄存放整合測試所需的固定音訊樣本。

## 必要樣本

| 檔案名稱 | 說明 | 用途 |
|---|---|---|
| `noise_sample.mp3` | 含穩定背景噪音（約 30 秒，16kHz mono）| 驗證去噪流程 |
| `silence_sample.wav` | 含超過 2 秒靜默片段（約 30 秒）| 驗證靜默剔除 |
| `short_sample.wav` | 短於分段設定的音訊（約 60 秒）| 驗證短音訊仍輸出 1 段 |
| `broken_sample.wav` | 損毀或不可解析的音訊 | 驗證單檔失敗決策流程 |
| `long_sample.mp3` | 超過 26 分鐘的音訊 | 驗證分段與重疊計算 |

## 建立方式

可使用 ffmpeg 產生測試樣本：

```bash
# 產生 30 秒 440Hz sine wave（含靜默）
ffmpeg -f lavfi -i "sine=frequency=440:duration=10,aevalsrc=0:duration=5,sine=frequency=440:duration=15" -ar 16000 -ac 1 silence_sample.wav

# 產生含雜訊的 mp3
ffmpeg -f lavfi -i "sine=frequency=440:duration=30" -af "aeval=sin(2*PI*440*t)+0.05*random(0):c=mono" -ar 16000 -ac 1 noise_sample.mp3

# 產生短樣本
ffmpeg -f lavfi -i "sine=frequency=440:duration=60" -ar 16000 -ac 1 short_sample.wav

# 產生損毀樣本
echo "not a wav file" > broken_sample.wav
```

## 注意事項

- 樣本檔**不應**加入 Git 版本控制（已在 .gitignore 排除 `*.mp3`、`*.wav`）
- CI 環境需在測試前執行樣本建立腳本
- 長音訊樣本（`long_sample.mp3`）可視需求由 CI 動態生成
