"""
打包冒煙測試 — 驗證應用程式模組可正常匯入與組裝。

注意：此測試不啟動 QApplication 視窗，僅驗證依賴鏈無斷裂。
完整平台冒煙測試需手動執行（見 tests/smoke/README.md）。
"""

from __future__ import annotations

import pytest


def test_app_module_importable() -> None:
    """app.py 的 main() 所有依賴必須可正常 import。"""
    from sonicslicer.application.batch_controller import BatchController  # noqa: F401
    from sonicslicer.domain.audio_processor import AudioProcessor  # noqa: F401
    from sonicslicer.domain.slicer import Slicer  # noqa: F401
    from sonicslicer.infrastructure.ffmpeg_gateway import FFmpegGateway  # noqa: F401
    from sonicslicer.infrastructure.filesystem_gateway import FileSystemGateway  # noqa: F401
    from sonicslicer.infrastructure.output_writer import OutputWriter  # noqa: F401
    from sonicslicer.workers.batch_pool import BatchPool  # noqa: F401


def test_dependency_assembly(qapp) -> None:
    """BatchController 能以真實依賴組裝，無初始化錯誤。"""
    from sonicslicer.application.batch_controller import BatchController
    from sonicslicer.domain.audio_processor import AudioProcessor
    from sonicslicer.domain.slicer import Slicer
    from sonicslicer.infrastructure.ffmpeg_gateway import FFmpegGateway
    from sonicslicer.infrastructure.filesystem_gateway import FileSystemGateway
    from sonicslicer.infrastructure.output_writer import OutputWriter
    from sonicslicer.workers.batch_pool import BatchPool

    ffmpeg_gw = FFmpegGateway()
    fs_gw = FileSystemGateway()
    audio_processor = AudioProcessor(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw)
    slicer = Slicer()
    output_writer = OutputWriter(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw)
    pool = BatchPool()
    controller = BatchController(
        batch_pool=pool,
        audio_processor=audio_processor,
        slicer=slicer,
        output_writer=output_writer,
    )
    assert controller is not None


def test_main_window_assembles_with_controller(qapp) -> None:
    """MainWindow 以完整 controller 初始化後，view_model 可存取。"""
    from sonicslicer.application.batch_controller import BatchController
    from sonicslicer.domain.audio_processor import AudioProcessor
    from sonicslicer.domain.slicer import Slicer
    from sonicslicer.infrastructure.ffmpeg_gateway import FFmpegGateway
    from sonicslicer.infrastructure.filesystem_gateway import FileSystemGateway
    from sonicslicer.infrastructure.output_writer import OutputWriter
    from sonicslicer.ui.main_window import MainWindow
    from sonicslicer.workers.batch_pool import BatchPool

    ffmpeg_gw = FFmpegGateway()
    fs_gw = FileSystemGateway()
    pool = BatchPool()
    controller = BatchController(
        batch_pool=pool,
        audio_processor=AudioProcessor(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw),
        slicer=Slicer(),
        output_writer=OutputWriter(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw),
    )

    window = MainWindow(controller=controller)
    pool.progress_updated.connect(window.view_model.on_progress)
    pool.file_error.connect(window.view_model.on_error)
    pool.job_completed.connect(window.view_model.on_completed)

    assert window.view_model is not None
    assert not window.view_model.is_running
