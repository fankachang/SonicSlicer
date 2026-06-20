# SonicSlicer - 桌面音訊處理工具
"""
SonicSlicer 音訊處理應用程式入口。

組裝完整依賴樹，並橋接 BatchPool 訊號至 UI ViewModel。
"""

import sys
import multiprocessing
from PyQt6.QtWidgets import QApplication

from sonicslicer.application.batch_controller import BatchController
from sonicslicer.domain.audio_processor import AudioProcessor
from sonicslicer.domain.slicer import Slicer
from sonicslicer.infrastructure.ffmpeg_gateway import FFmpegGateway
from sonicslicer.infrastructure.filesystem_gateway import FileSystemGateway
from sonicslicer.infrastructure.output_writer import OutputWriter
from sonicslicer.ui.main_window import MainWindow
from sonicslicer.workers.batch_pool import BatchPool


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("SonicSlicer")

    # 組裝基礎設施
    ffmpeg_gw = FFmpegGateway()
    fs_gw = FileSystemGateway()

    # 組裝領域服務
    audio_processor = AudioProcessor(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw)
    slicer = Slicer()
    output_writer = OutputWriter(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw)

    # 組裝 Pool 與 Controller
    pool = BatchPool()
    controller = BatchController(
        batch_pool=pool,
        audio_processor=audio_processor,
        slicer=slicer,
        output_writer=output_writer,
        ffmpeg_gateway=ffmpeg_gw,
    )

    # 建立主視窗（先建立，讓 UI 設定影響元件初始化）
    window = MainWindow(controller=None)

    # 組裝基礎設施
    ffmpeg_gw = FFmpegGateway()
    fs_gw = FileSystemGateway()

    # 組裝領域服務
    audio_processor = AudioProcessor(
        ffmpeg_gateway=ffmpeg_gw,
        fs_gateway=fs_gw,
    )
    slicer = Slicer()
    output_writer = OutputWriter(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw)

    # 組裝 Pool 與 Controller
    pool = BatchPool()
    controller = BatchController(
        batch_pool=pool,
        audio_processor=audio_processor,
        slicer=slicer,
        output_writer=output_writer,
        ffmpeg_gateway=ffmpeg_gw,
    )
    window.set_controller(controller)

    # 橋接 BatchPool 訊號 → BatchViewModel（單一路徑）
    pool.progress_updated.connect(window.view_model.on_progress)
    pool.file_error.connect(window.view_model.on_error)
    pool.job_completed.connect(window.view_model.on_completed)

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    multiprocessing.freeze_support()  # 防止 macOS spawn 重啟主程序產生多視窗
    main()
