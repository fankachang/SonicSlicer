#!/bin/bash
# SonicSlicer macOS .app 打包指令

set -e

# ── 設定 ffmpeg / ffprobe 路徑 ────────────────────────────────
FFMPEG_BIN="/opt/homebrew/bin/ffmpeg"
FFPROBE_BIN="/opt/homebrew/bin/ffprobe"
# ─────────────────────────────────────────────────────────────

# 確保 .venv 存在
if [ ! -d ".venv" ]; then
    echo "錯誤：找不到 .venv，請先執行 python -m venv .venv"
    exit 1
fi

# 複製 ffmpeg / ffprobe 到 bundled_binaries/
BINDIR="src/sonicslicer/infrastructure/packaging/bundled_binaries"
mkdir -p "$BINDIR"

if [ ! -f "$FFMPEG_BIN" ]; then
    echo "錯誤：找不到 ffmpeg：$FFMPEG_BIN"
    exit 1
fi
if [ ! -f "$FFPROBE_BIN" ]; then
    echo "錯誤：找不到 ffprobe：$FFPROBE_BIN"
    exit 1
fi

cp -f "$FFMPEG_BIN" "$BINDIR/ffmpeg"
cp -f "$FFPROBE_BIN" "$BINDIR/ffprobe"
echo "已複製 ffmpeg / ffprobe 到 $BINDIR"

# 執行打包
cd src/sonicslicer/infrastructure/packaging
../../../../.venv/bin/pyinstaller sonic_slicer.spec --noconfirm --distpath ../../../../dist