"""
SonicSlicer 主視窗 - 提供檔案清單、設定表單、進度區與執行入口。
"""

from __future__ import annotations

import shutil
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import (
    QDoubleSpinBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QPushButton,
    QProgressBar,
    QRadioButton,
    QSpinBox,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from sonicslicer.application.batch_controller import BatchController
from sonicslicer.application.dto import BatchJobRequest, ProcessingSettingsDTO
from sonicslicer.application.validators import ValidationError
from sonicslicer.ui.dialogs import FileErrorDialog, ValidationErrorDialog
from sonicslicer.ui.viewmodels import BatchViewModel, SettingsFormModel


class MainWindow(QMainWindow):
    """
    SonicSlicer 主視窗。

    包含：
    - 檔案清單區（拖放 / 選取）
    - 設定表單區（靜默閾值、切段長度、重疊、命名、輸出目錄）
    - 執行控制（開始按鈕）
    - 進度顯示區
    """

    def __init__(
        self,
        controller: BatchController | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("SonicSlicer")
        self.setMinimumSize(800, 600)

        self._controller = controller
        self._view_model = BatchViewModel()
        self._settings_form = SettingsFormModel()
        self._qsettings = QSettings("SonicSlicer", "SonicSlicer")

        self._build_ui()
        self._connect_signals()
        self._load_ffmpeg_paths()

    # ------------------------------------------------------------------
    # Public properties
    # ------------------------------------------------------------------

    @property
    def view_model(self) -> BatchViewModel:
        """回傳 BatchViewModel，供外部（如 app.py）橋接 pool 訊號。"""
        return self._view_model

    def set_controller(self, controller: BatchController) -> None:
        """在 app.py 完成 DI 組裝後設定 controller。"""
        self._controller = controller

    # ------------------------------------------------------------------
    # UI 建構
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)

        # 左側：檔案清單
        left_panel = self._build_file_panel()
        root_layout.addWidget(left_panel, stretch=3)

        # 右側：設定 + 控制 + 進度
        right_panel = self._build_right_panel()
        root_layout.addWidget(right_panel, stretch=2)

        self.setStatusBar(QStatusBar())

    def _build_file_panel(self) -> QWidget:
        group = QGroupBox("音訊檔案清單")
        layout = QVBoxLayout(group)

        self._file_list = QListWidget()
        layout.addWidget(self._file_list)

        btn_row = QHBoxLayout()
        self._add_btn = QPushButton("新增檔案…")
        self._clear_btn = QPushButton("清除清單")
        btn_row.addWidget(self._add_btn)
        btn_row.addWidget(self._clear_btn)
        layout.addLayout(btn_row)
        return group

    def _build_right_panel(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)

        layout.addWidget(self._build_settings_group())
        layout.addWidget(self._build_output_group())
        layout.addWidget(self._build_ffmpeg_group())
        layout.addWidget(self._build_control_group())
        layout.addStretch()
        return container

    def _build_settings_group(self) -> QGroupBox:
        group = QGroupBox("處理設定")
        layout = QVBoxLayout(group)

        # 靜默閾值
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("靜默閾值（秒）："))
        self._silence_spin = QDoubleSpinBox()
        self._silence_spin.setRange(0.1, 60.0)
        self._silence_spin.setValue(2.0)
        self._silence_spin.setSingleStep(0.5)
        row1.addWidget(self._silence_spin)
        layout.addLayout(row1)

        # 切段長度
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("切段長度（分鐘）："))
        self._segment_spin = QDoubleSpinBox()
        self._segment_spin.setRange(0.1, 360.0)
        self._segment_spin.setValue(10.0)
        self._segment_spin.setSingleStep(1.0)
        row2.addWidget(self._segment_spin)
        layout.addLayout(row2)

        # 重疊秒數
        row3 = QHBoxLayout()
        row3.addWidget(QLabel("重疊秒數："))
        self._overlap_spin = QDoubleSpinBox()
        self._overlap_spin.setRange(0.0, 600.0)
        self._overlap_spin.setValue(10.0)
        row3.addWidget(self._overlap_spin)
        layout.addLayout(row3)

        # 去噪強度（dB）
        row_db = QHBoxLayout()
        row_db.addWidget(QLabel("去噪強度（dB）："))
        self._noise_db_spin = QSpinBox()
        self._noise_db_spin.setRange(5, 30)
        self._noise_db_spin.setValue(10)
        row_db.addWidget(self._noise_db_spin)
        layout.addLayout(row_db)

        # 命名格式
        row4 = QHBoxLayout()
        row4.addWidget(QLabel("命名格式："))
        self._naming_edit = QLineEdit("{source_name}_part{index}")
        row4.addWidget(self._naming_edit)
        layout.addLayout(row4)

        # 併發上限
        row5 = QHBoxLayout()
        row5.addWidget(QLabel("併發上限："))
        self._concurrency_spin = QSpinBox()
        self._concurrency_spin.setRange(1, 8)
        self._concurrency_spin.setValue(2)
        row5.addWidget(self._concurrency_spin)
        layout.addLayout(row5)

        return group

    def _build_output_group(self) -> QGroupBox:
        group = QGroupBox("輸出設定")
        layout = QVBoxLayout(group)

        self._source_dir_radio = QRadioButton("輸出至來源目錄")
        self._custom_dir_radio = QRadioButton("輸出至自訂目錄：")
        self._source_dir_radio.setChecked(True)
        layout.addWidget(self._source_dir_radio)

        dir_row = QHBoxLayout()
        dir_row.addWidget(self._custom_dir_radio)
        self._output_dir_edit = QLineEdit()
        self._output_dir_edit.setEnabled(False)
        self._browse_btn = QPushButton("瀏覽…")
        self._browse_btn.setEnabled(False)
        dir_row.addWidget(self._output_dir_edit)
        dir_row.addWidget(self._browse_btn)
        layout.addLayout(dir_row)

        return group

    def _build_ffmpeg_group(self) -> QGroupBox:
        group = QGroupBox("ffmpeg 路徑")
        layout = QVBoxLayout(group)

        # ffmpeg
        row_ff = QHBoxLayout()
        row_ff.addWidget(QLabel("ffmpeg："))
        self._ffmpeg_edit = QLineEdit()
        self._ffmpeg_edit.setPlaceholderText("留空使用系統 PATH")
        row_ff.addWidget(self._ffmpeg_edit)
        self._ffmpeg_browse_btn = QPushButton("瀏覽…")
        row_ff.addWidget(self._ffmpeg_browse_btn)
        layout.addLayout(row_ff)

        # ffprobe
        row_fp = QHBoxLayout()
        row_fp.addWidget(QLabel("ffprobe："))
        self._ffprobe_edit = QLineEdit()
        self._ffprobe_edit.setPlaceholderText("留空使用系統 PATH")
        row_fp.addWidget(self._ffprobe_edit)
        self._ffprobe_browse_btn = QPushButton("瀏覽…")
        row_fp.addWidget(self._ffprobe_browse_btn)
        layout.addLayout(row_fp)

        return group

    def _build_control_group(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)

        self._start_btn = QPushButton("開始處理")
        self._start_btn.setMinimumHeight(40)
        layout.addWidget(self._start_btn)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        layout.addWidget(self._progress_bar)

        self._status_label = QLabel("就緒")
        layout.addWidget(self._status_label)

        return container

    # ------------------------------------------------------------------
    # Signal 連接
    # ------------------------------------------------------------------

    def _connect_signals(self) -> None:
        self._add_btn.clicked.connect(self._on_add_files)
        self._clear_btn.clicked.connect(self._on_clear_files)
        self._start_btn.clicked.connect(self._on_start)
        self._custom_dir_radio.toggled.connect(self._on_custom_dir_toggled)
        self._browse_btn.clicked.connect(self._on_browse_output_dir)
        self._ffmpeg_browse_btn.clicked.connect(
            lambda: self._on_browse_binary(self._ffmpeg_edit, "ffmpeg"))
        self._ffprobe_browse_btn.clicked.connect(
            lambda: self._on_browse_binary(self._ffprobe_edit, "ffprobe"))
        self._ffmpeg_edit.textChanged.connect(self._save_ffmpeg_paths)
        self._ffprobe_edit.textChanged.connect(self._save_ffmpeg_paths)

        self._view_model.progress_changed.connect(self._on_progress)
        self._view_model.error_occurred.connect(self._on_error)
        self._view_model.job_completed.connect(self._on_completed)
        self._view_model.validation_failed.connect(self._on_validation_failed)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "選取音訊檔案",
            str(Path.home()),
            "音訊檔案 (*.mp3 *.wav)",
        )
        if paths:
            current = [self._file_list.item(i).text()
                       for i in range(self._file_list.count())]
            for p in paths:
                if p not in current:
                    self._file_list.addItem(p)

    def _on_clear_files(self) -> None:
        self._file_list.clear()

    def _on_custom_dir_toggled(self, checked: bool) -> None:
        self._output_dir_edit.setEnabled(checked)
        self._browse_btn.setEnabled(checked)

    def _on_browse_output_dir(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "選取輸出目錄")
        if directory:
            self._output_dir_edit.setText(directory)

    def _on_browse_binary(self, edit: QLineEdit, name: str) -> None:
        path, _ = QFileDialog.getOpenFileName(self, f"選取 {name} 執行檔")
        if path:
            edit.setText(path)

    def _load_ffmpeg_paths(self) -> None:
        """從 QSettings 讀取已儲存路徑；若無則嘗試自動偵測系統 PATH。"""
        saved_ff = self._qsettings.value("ffmpeg_path", "")
        saved_fp = self._qsettings.value("ffprobe_path", "")
        self._ffmpeg_edit.setText(saved_ff or shutil.which("ffmpeg") or "")
        self._ffprobe_edit.setText(saved_fp or shutil.which("ffprobe") or "")

    def _save_ffmpeg_paths(self) -> None:
        """路徑變更時自動儲存至 QSettings。"""
        self._qsettings.setValue("ffmpeg_path", self._ffmpeg_edit.text())
        self._qsettings.setValue("ffprobe_path", self._ffprobe_edit.text())

    def _on_start(self) -> None:
        if self._controller is None:
            self._status_label.setText("控制器尚未初始化")
            return

        files = [
            self._file_list.item(i).text()
            for i in range(self._file_list.count())
        ]

        settings = ProcessingSettingsDTO(
            silence_threshold_seconds=self._silence_spin.value(),
            segment_length_minutes=self._segment_spin.value(),
            overlap_seconds=self._overlap_spin.value(),
            noise_reduction_db=float(self._noise_db_spin.value()),
            output_directory_mode=(
                "custom_directory" if self._custom_dir_radio.isChecked()
                else "source_directory"
            ),
            output_directory=(
                self._output_dir_edit.text() or None
            ),
            naming_pattern=self._naming_edit.text(),
            overwrite_existing=True,
            ffmpeg_path=self._ffmpeg_edit.text() or None,
            ffprobe_path=self._ffprobe_edit.text() or None,
        )

        request = BatchJobRequest(
            files=files,
            settings=settings,
            max_concurrency=self._concurrency_spin.value(),
        )

        try:
            self._controller.start(request)
            self._view_model.mark_running()
            self._start_btn.setEnabled(False)
            self._status_label.setText("處理中…")
        except ValidationError as exc:
            self._view_model.on_validation_failed(exc.errors)

    def _on_progress(self, event) -> None:
        self._progress_bar.setValue(int(event.percent))
        self._status_label.setText(
            f"處理中：{event.current_file} ({event.completed_files}/{event.total_files})"
        )

    def _on_error(self, event) -> None:
        if self._controller is None:
            return
        dialog = FileErrorDialog(
            file_name=event.file_name,
            reason=event.reason,
            parent=self,
        )
        dialog.exec()
        self._controller.handle_file_error(
            job_id=event.job_id,
            file_id=event.file_id,
            decision=dialog.result_decision,
        )

    def _on_completed(self, event) -> None:
        self._start_btn.setEnabled(True)
        self._progress_bar.setValue(100)
        msg = (
            f"完成 — 成功：{event.successful_files}，"
            f"失敗：{event.failed_files}，"
            f"空輸出：{event.empty_output_files}"
        )
        if event.stopped_by_user:
            msg += "（使用者停止）"
        self._status_label.setText(msg)

    def _on_validation_failed(self, errors: dict) -> None:
        dialog = ValidationErrorDialog(errors, parent=self)
        dialog.exec()
