#!/bin/bash
# SonicSlicer Windows .exe 打包指令

set -e

# ── 設定 ffmpeg / ffprobe 路徑 ────────────────────────────────
FFMPEG_BIN="C:/ffmpeg/bin/ffmpeg.exe"
FFPROBE_BIN="C:/ffmpeg/bin/ffprobe.exe"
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

cp -f "$FFMPEG_BIN" "$BINDIR/ffmpeg.exe"
cp -f "$FFPROBE_BIN" "$BINDIR/ffprobe.exe"
echo "已複製 ffmpeg / ffprobe 到 $BINDIR"

# 執行打包
cd src/sonicslicer/infrastructure/packaging
../../../../.venv/bin/pyinstaller sonic_slicer.spec --noconfirm --distpath ../../../../dist