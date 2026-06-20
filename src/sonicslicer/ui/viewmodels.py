"""
SonicSlicer UI ViewModels

UI 可觀察的狀態物件，與 BatchController 同步。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal


class BatchViewModel(QObject):
    """
    UI 主視窗可訂閱的批次狀態 ViewModel。

    訊號：
        files_changed          — 檔案清單變更
        progress_changed       — 整體進度更新
        error_occurred         — 單檔錯誤（等待決策）
        job_completed          — 批次完成
        validation_failed      — 欄位驗證失敗
    """

    files_changed = pyqtSignal(list)        # list[FileRowModel]
    progress_changed = pyqtSignal(object)   # JobProgressEvent
    error_occurred = pyqtSignal(object)     # FileErrorEvent
    job_completed = pyqtSignal(object)      # JobCompletedEvent
    validation_failed = pyqtSignal(dict)    # field -> message

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._files: list[FileRowModel] = []
        self._is_running: bool = False

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        return self._is_running

    @property
    def files(self) -> list[FileRowModel]:
        return list(self._files)

    # ------------------------------------------------------------------
    # Mutators
    # ------------------------------------------------------------------

    def set_files(self, paths: list[str]) -> None:
        self._files = [
            FileRowModel(source_path=Path(p), display_name=Path(p).name)
            for p in paths
        ]
        self.files_changed.emit(self._files)

    def clear_files(self) -> None:
        self._files = []
        self.files_changed.emit(self._files)

    def on_progress(self, event) -> None:
        self.progress_changed.emit(event)

    def on_error(self, event) -> None:
        self.error_occurred.emit(event)

    def on_completed(self, event) -> None:
        self._is_running = False
        self.job_completed.emit(event)

    def on_validation_failed(self, errors: dict) -> None:
        self.validation_failed.emit(errors)

    def mark_running(self) -> None:
        self._is_running = True


@dataclass
class FileRowModel:
    """UI 檔案清單中每一列的顯示資料。"""

    source_path: Path
    display_name: str
    status: str = "pending"
    message: str = ""
    output_paths: list[Path] = field(default_factory=list)


@dataclass
class SettingsFormModel:
    """UI 設定表單的資料綁定模型。"""

    silence_threshold_seconds: float = 2.0
    segment_length_minutes: float = 10.0
    overlap_seconds: float = 10.0
    output_directory_mode: str = "source_directory"
    output_directory: str = ""
    naming_pattern: str = "{source_name}_part{index}"
    max_concurrency: int = 1
    overwrite_existing: bool = True
